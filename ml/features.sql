-- UniLink ML özellik sözleşmesi (v1)
-- Birim: (ip_address, 1 dakikalık pencere). Java (çalışma anı) ve Python (eğitim) bu tanımı birebir uygular.
-- Kurallar:
--  * Sayımlar event_type'a değil durum koduna göre yapılır (c401 hariç, aşağıya bak).
--  * status_code = 429 satırları (bizim engelleme kararımız) hiçbir özelliğe girmez.
--  * c401 yalnızca ACCESS_DENIED + 401 (korumalı uca anonim erişim); giriş hataları login_fail_count'ta sayılır.
SELECT
    ip_address,
    date_trunc('minute', occurred_at)                                           AS minute,
  count(*)                                                                    AS req_count,
  count(DISTINCT path_pattern)                                                AS distinct_paths,
  coalesce(count(*) FILTER (WHERE status_code BETWEEN 400 AND 499)::float
           / nullif(count(*), 0), 0)                                          AS err_4xx_ratio,
  count(*) FILTER (WHERE event_type = 'ACCESS_DENIED' AND status_code = 401)  AS c401,
  count(*) FILTER (WHERE status_code = 403)                                   AS c403,
  count(*) FILTER (WHERE status_code = 404)                                   AS c404,
  count(*) FILTER (WHERE event_type = 'LOGIN_FAILURE')                        AS login_fail_count,
  count(DISTINCT NULLIF(login_identifier_hash, ''))                                       AS distinct_login_ids,
  coalesce(count(*) FILTER (WHERE http_method IN ('POST','PUT','PATCH','DELETE'))::float
           / nullif(count(*), 0), 0)                                          AS write_ratio,
  count(*) FILTER (WHERE path_pattern LIKE '/api/admin/%')                    AS admin_path_hits
FROM security_events
WHERE occurred_at > now() - interval '1 day'
  AND status_code <> 429
GROUP BY ip_address, date_trunc('minute', occurred_at)
ORDER BY req_count DESC;