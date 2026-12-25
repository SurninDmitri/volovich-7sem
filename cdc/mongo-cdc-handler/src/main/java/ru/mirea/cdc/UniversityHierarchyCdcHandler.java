package ru.mirea.cdc;

import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.DeleteOneModel;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.ReplaceOneModel;
import com.mongodb.client.model.ReplaceOptions;
import com.mongodb.client.model.WriteModel;
import com.mongodb.kafka.connect.sink.MongoSinkTopicConfig;
import com.mongodb.kafka.connect.sink.cdc.CdcHandler;
import com.mongodb.kafka.connect.sink.converter.SinkDocument;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.TreeMap;
import org.bson.BsonArray;
import org.bson.BsonDocument;
import org.bson.BsonInt32;
import org.bson.BsonValue;

public class UniversityHierarchyCdcHandler extends CdcHandler {

    private static final List<String> UNIVERSITY_FIELDS = List.of(
        "id", "code", "name", "short_name", "address", "website"
    );
    private static final List<String> INSTITUTE_FIELDS = List.of("id", "code", "name");
    private static final List<String> DEPARTMENT_FIELDS = List.of("id", "code", "name");
    private static final List<String> SPECIALTY_FIELDS = List.of(
        "id", "code", "name", "degree_level", "duration_years"
    );
    private static final List<String> GROUP_FIELDS = List.of(
        "id", "code", "training_profile", "enrollment_year", "curator_name", "group_leader_student_id"
    );

    private static final Object LOCK = new Object();
    private static final Map<Integer, BsonDocument> universities = new TreeMap<>();
    private static final Map<Integer, BsonDocument> institutes = new TreeMap<>();
    private static final Map<Integer, BsonDocument> departments = new TreeMap<>();
    private static final Map<Integer, BsonDocument> specialties = new TreeMap<>();
    private static final Map<String, BsonDocument> departmentSpecialties = new TreeMap<>();
    private static final Map<Integer, BsonDocument> groups = new TreeMap<>();
    private static boolean hydrated;

    public UniversityHierarchyCdcHandler(final MongoSinkTopicConfig config) {
        super(config);
    }

    @Override
    public Optional<WriteModel<BsonDocument>> handle(final SinkDocument doc) {
        BsonDocument value = doc.getValueDoc().orElse(null);
        if (value == null || !value.containsKey("op") || !value.isDocument("source")) {
            return Optional.empty();
        }
        synchronized (LOCK) {
            ensureHydrated();

            String op = value.getString("op").getValue();
            String table = value.getDocument("source").getString("table").getValue();
            BsonDocument row = "d".equals(op)
                ? (value.isDocument("before") ? value.getDocument("before") : null)
                : (value.isDocument("after") ? value.getDocument("after") : null);
            if (row == null) {
                return Optional.empty();
            }

            Integer affectedUniversityId = applyChange(table, op, row);
            if (affectedUniversityId == null) {
                return Optional.empty();
            }
            if ("universities".equals(table) && "d".equals(op)) {
                return Optional.of(new DeleteOneModel<>(Filters.eq("_id", new BsonInt32(affectedUniversityId))));
            }
            if (!universities.containsKey(affectedUniversityId)) {
                return Optional.empty();
            }
            return Optional.of(new ReplaceOneModel<>(
                Filters.eq("_id", new BsonInt32(affectedUniversityId)),
                buildUniversityDoc(affectedUniversityId),
                new ReplaceOptions().upsert(true)
            ));
        }
    }

    private Integer applyChange(final String table, final String op, final BsonDocument row) {
        boolean isDelete = "d".equals(op);
        switch (table) {
            case "universities": {
                int id = asInt(row.get("id"));
                if (isDelete) {
                    universities.remove(id);
                } else {
                    universities.put(id, row.clone());
                }
                return id;
            }
            case "institutes": {
                int id = asInt(row.get("id"));
                Integer oldUid = universityForInstitute(id);
                if (isDelete) {
                    institutes.remove(id);
                    return oldUid;
                }
                institutes.put(id, row.clone());
                return asInt(row.get("university_id"));
            }
            case "departments": {
                int id = asInt(row.get("id"));
                Integer oldUid = universityForDepartment(id);
                if (isDelete) {
                    departments.remove(id);
                    return oldUid;
                }
                departments.put(id, row.clone());
                Integer newUid = universityForInstitute(asInt(row.get("institute_id")));
                return newUid != null ? newUid : oldUid;
            }
            case "specialties": {
                int id = asInt(row.get("id"));
                if (isDelete) {
                    specialties.remove(id);
                } else {
                    specialties.put(id, row.clone());
                }
                return universityForSpecialty(id);
            }
            case "department_specialties": {
                int deptId = asInt(row.get("department_id"));
                int specId = asInt(row.get("specialty_id"));
                String key = String.format("%010d:%010d", deptId, specId);
                if (isDelete) {
                    departmentSpecialties.remove(key);
                } else {
                    departmentSpecialties.put(key, row.clone());
                }
                return universityForDepartment(deptId);
            }
            case "study_groups": {
                int id = asInt(row.get("id"));
                Integer oldUid = universityForGroup(id);
                if (isDelete) {
                    groups.remove(id);
                    return oldUid;
                }
                groups.put(id, row.clone());
                Integer newUid = universityForDepartment(asInt(row.get("department_id")));
                return newUid != null ? newUid : oldUid;
            }
            default:
                return null;
        }
    }

    private BsonDocument buildUniversityDoc(final int universityId) {
        BsonDocument univ = universities.get(universityId);
        BsonDocument result = new BsonDocument("_id", new BsonInt32(universityId));
        copyFields(univ, result, UNIVERSITY_FIELDS);

        BsonArray instArray = new BsonArray();
        for (BsonDocument inst : institutes.values()) {
            if (asInt(inst.get("university_id")) != universityId) {
                continue;
            }
            int instId = asInt(inst.get("id"));
            BsonDocument instDoc = new BsonDocument();
            copyFields(inst, instDoc, INSTITUTE_FIELDS);

            BsonArray deptArray = new BsonArray();
            for (BsonDocument dept : departments.values()) {
                if (asInt(dept.get("institute_id")) != instId) {
                    continue;
                }
                int deptId = asInt(dept.get("id"));
                BsonDocument deptDoc = new BsonDocument();
                copyFields(dept, deptDoc, DEPARTMENT_FIELDS);

                BsonArray specArray = new BsonArray();
                for (BsonDocument link : departmentSpecialties.values()) {
                    if (asInt(link.get("department_id")) != deptId) {
                        continue;
                    }
                    int specId = asInt(link.get("specialty_id"));
                    BsonDocument spec = specialties.get(specId);
                    if (spec == null) {
                        continue;
                    }
                    BsonDocument specDoc = new BsonDocument();
                    copyFields(spec, specDoc, SPECIALTY_FIELDS);
                    specDoc.put("is_primary", link.get("is_primary"));

                    BsonArray groupArray = new BsonArray();
                    for (BsonDocument grp : groups.values()) {
                        if (asInt(grp.get("department_id")) == deptId
                                && asInt(grp.get("specialty_id")) == specId) {
                            BsonDocument grpDoc = new BsonDocument();
                            copyFields(grp, grpDoc, GROUP_FIELDS);
                            groupArray.add(grpDoc);
                        }
                    }
                    specDoc.put("groups", groupArray);
                    specArray.add(specDoc);
                }
                deptDoc.put("specialties", specArray);
                deptArray.add(deptDoc);
            }
            instDoc.put("departments", deptArray);
            instArray.add(instDoc);
        }
        result.put("institutes", instArray);
        return result;
    }

    private void ensureHydrated() {
        if (hydrated) {
            return;
        }
        // MongoSinkTopicConfig excludes the connector-wide connection.uri.
        String uri = getConfig().originalsStrings().get("hierarchy.connection.uri");
        if (uri == null) {
            throw new IllegalStateException("Missing hierarchy.connection.uri");
        }
        String dbName = getConfig().getString(MongoSinkTopicConfig.DATABASE_CONFIG);
        String collName = getConfig().getString(MongoSinkTopicConfig.COLLECTION_CONFIG);
        try (MongoClient client = MongoClients.create(uri)) {
            MongoCollection<BsonDocument> coll = client.getDatabase(dbName)
                .getCollection(collName, BsonDocument.class);
            for (BsonDocument univDoc : coll.find()) {
                int uid = asInt(univDoc.get("id"));
                BsonDocument univRow = new BsonDocument();
                copyFields(univDoc, univRow, UNIVERSITY_FIELDS);
                universities.put(uid, univRow);

                if (!univDoc.isArray("institutes")) {
                    continue;
                }
                for (BsonValue instVal : univDoc.getArray("institutes")) {
                    BsonDocument instDoc = instVal.asDocument();
                    int instId = asInt(instDoc.get("id"));
                    BsonDocument instRow = new BsonDocument();
                    copyFields(instDoc, instRow, INSTITUTE_FIELDS);
                    instRow.put("university_id", new BsonInt32(uid));
                    institutes.put(instId, instRow);

                    if (!instDoc.isArray("departments")) {
                        continue;
                    }
                    for (BsonValue deptVal : instDoc.getArray("departments")) {
                        BsonDocument deptDoc = deptVal.asDocument();
                        int deptId = asInt(deptDoc.get("id"));
                        BsonDocument deptRow = new BsonDocument();
                        copyFields(deptDoc, deptRow, DEPARTMENT_FIELDS);
                        deptRow.put("institute_id", new BsonInt32(instId));
                        departments.put(deptId, deptRow);

                        if (!deptDoc.isArray("specialties")) {
                            continue;
                        }
                        for (BsonValue specVal : deptDoc.getArray("specialties")) {
                            BsonDocument specDoc = specVal.asDocument();
                            int specId = asInt(specDoc.get("id"));
                            BsonDocument specRow = new BsonDocument();
                            copyFields(specDoc, specRow, SPECIALTY_FIELDS);
                            specialties.put(specId, specRow);

                            BsonDocument linkRow = new BsonDocument()
                                .append("department_id", new BsonInt32(deptId))
                                .append("specialty_id", new BsonInt32(specId))
                                .append("is_primary", specDoc.get("is_primary"));
                            departmentSpecialties.put(String.format("%010d:%010d", deptId, specId), linkRow);

                            if (!specDoc.isArray("groups")) {
                                continue;
                            }
                            for (BsonValue grpVal : specDoc.getArray("groups")) {
                                BsonDocument grpDoc = grpVal.asDocument();
                                int grpId = asInt(grpDoc.get("id"));
                                BsonDocument grpRow = new BsonDocument();
                                copyFields(grpDoc, grpRow, GROUP_FIELDS);
                                grpRow.put("department_id", new BsonInt32(deptId));
                                grpRow.put("specialty_id", new BsonInt32(specId));
                                groups.put(grpId, grpRow);
                            }
                        }
                    }
                }
            }
        }
        hydrated = true;
    }

    private Integer universityForInstitute(final int instituteId) {
        BsonDocument inst = institutes.get(instituteId);
        return inst != null ? asInt(inst.get("university_id")) : null;
    }

    private Integer universityForDepartment(final int departmentId) {
        BsonDocument dept = departments.get(departmentId);
        return dept != null ? universityForInstitute(asInt(dept.get("institute_id"))) : null;
    }

    private Integer universityForSpecialty(final int specialtyId) {
        for (BsonDocument link : departmentSpecialties.values()) {
            if (asInt(link.get("specialty_id")) == specialtyId) {
                Integer uid = universityForDepartment(asInt(link.get("department_id")));
                if (uid != null) {
                    return uid;
                }
            }
        }
        return null;
    }

    private Integer universityForGroup(final int groupId) {
        BsonDocument grp = groups.get(groupId);
        return grp != null ? universityForDepartment(asInt(grp.get("department_id"))) : null;
    }

    private static void copyFields(final BsonDocument src, final BsonDocument dst, final List<String> fields) {
        for (String field : fields) {
            if (src.containsKey(field)) {
                dst.put(field, src.get(field));
            }
        }
    }

    private static int asInt(final BsonValue value) {
        return value.asNumber().intValue();
    }
}
