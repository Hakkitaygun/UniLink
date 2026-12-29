package com.hakkitaygun.unilink.security.ml;

import com.hakkitaygun.unilink.security.risk.RiskScoreStore;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.time.temporal.ChronoUnit;
import java.util.List;

@Component
public class MlRiskSweep {

    private static final Logger log = LoggerFactory.getLogger(MlRiskSweep.class);

    /**
     * features.sql ile BİREBİR aynı 10 özellik; tek fark: tek dakika penceresi + NULLIF
     * (boş login hash sayılmasın). Gövde iki kez kullanılır, yalnızca kimlik ekseni değişir:
     * <ul>
     *   <li>{@code ip_address} → {@code ip:<adres>} kovası, anonim istekler dahil</li>
     *   <li>{@code user_id} → {@code user:<uuid>} kovası, yalnızca kimlik doğrulanmış olaylar</li>
     * </ul>
     * Kullanıcı ekseninde {@code user_id IS NULL} satırlarının elenmesi, eğitim tarafındaki
     * build_features_user.py kuralının aynısıdır: kullanıcı, kim olduğu doğrulanmadan bilinemez.
     * Yer tutucular String.formatted yerine replace ile doldurulur; SQL içinde '%' karakteri var.
     */
    private static final String SQL_BODY = """
            SELECT {KEY}                                                                       AS bucket_key,
                   count(*)                                                                    AS req_count,
                   count(DISTINCT path_pattern)                                                AS distinct_paths,
                   coalesce(count(*) FILTER (WHERE status_code BETWEEN 400 AND 499)::float
                            / nullif(count(*), 0), 0)                                          AS err_4xx_ratio,
                   count(*) FILTER (WHERE event_type = 'ACCESS_DENIED' AND status_code = 401)  AS c401,
                   count(*) FILTER (WHERE status_code = 403)                                   AS c403,
                   count(*) FILTER (WHERE status_code = 404)                                   AS c404,
                   count(*) FILTER (WHERE event_type = 'LOGIN_FAILURE')                        AS login_fail_count,
                   count(DISTINCT NULLIF(login_identifier_hash, ''))                           AS distinct_login_ids,
                   coalesce(count(*) FILTER (WHERE http_method IN ('POST','PUT','PATCH','DELETE'))::float
                            / nullif(count(*), 0), 0)                                          AS write_ratio,
                   count(*) FILTER (WHERE path_pattern LIKE '/api/admin/%'
                                      AND status_code IN (401, 403, 404))                      AS admin_path_hits
            FROM security_events
            WHERE occurred_at >= ? AND occurred_at < ? AND status_code <> 429
              {EXTRA}
            GROUP BY {KEY}
            HAVING count(*) >= 2   -- tek istekli dakika: eğitim dağılımı dışında, yanlış pozitif kaynağı
            """;

    private static final String SQL_IP = SQL_BODY
            .replace("{KEY}", "ip_address")
            .replace("{EXTRA}", "");

    private static final String SQL_USER = SQL_BODY
            .replace("{KEY}", "user_id")
            .replace("{EXTRA}", "AND user_id IS NOT NULL");

    private final JdbcTemplate jdbc;
    private final MlScoringClient ml;
    private final RiskScoreStore riskStore;
    private final boolean enabled;
    private final boolean userAxisEnabled;

    private Instant lastScored;

    public MlRiskSweep(JdbcTemplate jdbc, MlScoringClient ml, RiskScoreStore riskStore,
                       @Value("${app.security.ml.enabled:false}") boolean enabled,
                       @Value("${app.security.ml.user-axis-enabled:true}") boolean userAxisEnabled) {
        this.jdbc = jdbc;
        this.ml = ml;
        this.riskStore = riskStore;
        this.enabled = enabled;
        this.userAxisEnabled = userAxisEnabled;
    }

    @Scheduled(fixedDelayString = "${app.security.ml.sweep-ms:60000}",
            initialDelayString = "${app.security.ml.sweep-ms:60000}")
    public void sweep() {
        if (!enabled) return;
        Instant currentMinute = Instant.now().truncatedTo(ChronoUnit.MINUTES);
        if (lastScored == null) lastScored = currentMinute.minus(1, ChronoUnit.MINUTES);
        int guard = 0;
        while (lastScored.isBefore(currentMinute) && guard++ < 10) {   // kaçan dakikaları telafi et (max 10)
            Instant end = lastScored.plus(1, ChronoUnit.MINUTES);
            scoreWindow(lastScored, end);
            lastScored = end;
        }
    }

    private void scoreWindow(Instant start, Instant end) {
        long now = System.currentTimeMillis();
        OffsetDateTime s = start.atOffset(ZoneOffset.UTC), e = end.atOffset(ZoneOffset.UTC);
        scorePass(SQL_IP, "ip:", "ip", s, e, now);
        if (userAxisEnabled) {
            scorePass(SQL_USER, "user:", "user", s, e, now);
        }
    }

    /**
     * Bir eksenin tek dakikalık taraması. Kova öneki ({@code ip:} / {@code user:}) kural motorunun
     * kullandığı anahtarla aynıdır; böylece ML katkısı kural skoruyla aynı kovada birikir.
     */
    private void scorePass(String sql, String prefix, String axis,
                           OffsetDateTime s, OffsetDateTime e, long now) {
        List<Object[]> rows = jdbc.query(sql, (rs, i) -> new Object[]{
                rs.getString("bucket_key"),
                new MlFeatures(rs.getInt("req_count"), rs.getInt("distinct_paths"), rs.getDouble("err_4xx_ratio"),
                        rs.getInt("c401"), rs.getInt("c403"), rs.getInt("c404"),
                        rs.getInt("login_fail_count"), rs.getInt("distinct_login_ids"),
                        rs.getDouble("write_ratio"), rs.getInt("admin_path_hits"))
        }, s, e);

        int flagged = 0;
        for (Object[] row : rows) {
            double mlScore = ml.score((MlFeatures) row[1], axis);
            if (mlScore > 0) {                                  // ml_score>0  ==  anomali (eşiğin üstünde)
                riskStore.add(prefix + row[0], 0.4 * mlScore * 100, now, RiskScoreStore.Source.ML);
                flagged++;
            }
        }
        if (flagged > 0) {
            log.info("ML tarama {} [{} ekseni]: {} kimlik, {} anomali işaretlendi",
                    s.toLocalTime(), axis, rows.size(), flagged);
        } else if (!rows.isEmpty()) {
            log.debug("ML tarama {} [{} ekseni]: {} kimlik, anomali yok", s.toLocalTime(), axis, rows.size());
        }
    }
}
