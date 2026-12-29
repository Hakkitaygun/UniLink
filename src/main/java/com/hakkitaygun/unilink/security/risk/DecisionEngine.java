package com.hakkitaygun.unilink.security.risk;

import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.util.Set;

@Component
@RequiredArgsConstructor
public class DecisionEngine {

    public enum Action { ALLOW, THROTTLE, BLOCK_WRITES, BLOCK }

    public record Decision(Action action, RiskBand band, long retryAfterSeconds, String message) {

        static Decision allow(RiskBand band) {
            return new Decision(Action.ALLOW, band, 0, null);
        }
    }

    private static final Set<String> WRITE_METHODS = Set.of("POST", "PUT", "PATCH", "DELETE");
    private static final Set<String> ALWAYS_ALLOWED = Set.of("/api/auth/logout", "/api/auth/refresh");

    private static final String MSG_THROTTLE =
            "Çok fazla istek gönderdiniz. Lütfen bir süre bekleyip tekrar deneyin.";
    private static final String MSG_BLOCK_WRITES =
            "Olağan dışı etkinlik algılandı; bu işlem geçici olarak kısıtlandı. Lütfen bir süre sonra tekrar deneyin.";
    private static final String MSG_BLOCK =
            "Olağan dışı etkinlik nedeniyle erişiminiz geçici olarak kısıtlandı. Lütfen bir süre sonra tekrar deneyin.";
    private static final String MSG_AUTH_SLOW =
            "Bu adresten gelen giriş denemeleri geçici olarak yavaşlatıldı. Lütfen biraz sonra tekrar deneyin.";

    /** Kimlik doğrulama uçları hiçbir zaman tamamen kapatılmaz, yalnızca yavaşlatılır. */
    private static final String AUTH_PREFIX = "/api/auth/";
    private static final String IP_PREFIX = "ip:";

    private final RiskScoreStore store;
    private final SlidingWindowCounter counter;

    @Value("${app.security.enforcement.auth-throttle.high-seconds:10}")
    private long authThrottleHighSeconds;

    @Value("${app.security.enforcement.auth-throttle.critical-seconds:60}")
    private long authThrottleCriticalSeconds;

    @Value("${app.security.enforcement.throttle-per-minute:30}")
    private int throttlePerMinute;

    public Decision decide(String identity, String method, String path, long nowMs) {
        // Ortak IP'ler (kampüs NAT, eduroam) yüzünden kimlik doğrulama uçları hiçbir zaman
        // tamamen kapatılmaz: bir kullanıcının hatalı girişleri, aynı adresten giren
        // başkalarının giriş yapmasını engellememeli. Kaba kuvvet hacme dayandığı için
        // yavaşlatma onu etkisiz bırakır; hedefli saldırıyı AccountLockoutRule durdurur.
        boolean authYolu = identity.startsWith(IP_PREFIX) && path.startsWith(AUTH_PREFIX);

        long blockedUntil = store.blockedUntil(identity, nowMs);
        if (blockedUntil > 0) {
            if (authYolu) {
                return authYavaslatma(identity, RiskBand.CRITICAL, authThrottleCriticalSeconds, nowMs);
            }
            long retry = Math.max(1, (blockedUntil - nowMs + 999) / 1000);
            return new Decision(Action.BLOCK, RiskBand.CRITICAL, retry, MSG_BLOCK);
        }

        double score = store.get(identity, nowMs);
        RiskBand band = RiskBand.of(score);

        switch (band) {
            case HIGH -> {
                if (authYolu) {
                    return authYavaslatma(identity, band, authThrottleHighSeconds, nowMs);
                }
                if (WRITE_METHODS.contains(method) && !ALWAYS_ALLOWED.contains(path)) {
                    long retry = Math.max(30, store.secondsUntilBelow(identity, 60, nowMs));
                    return new Decision(Action.BLOCK_WRITES, band, retry, MSG_BLOCK_WRITES);
                }
            }
            case MEDIUM -> {
                int count = counter.hit("throttle:" + identity, nowMs, 60_000);
                if (count > throttlePerMinute) {
                    return new Decision(Action.THROTTLE, band, 30, MSG_THROTTLE);
                }
            }
            case CRITICAL -> {
                if (authYolu) {
                    return authYavaslatma(identity, band, authThrottleCriticalSeconds, nowMs);
                }
                return new Decision(Action.BLOCK, band, 60, MSG_BLOCK);
            }
            default -> {
            }
        }
        return Decision.allow(band);
    }

    /**
     * Pencere başına tek denemeye izin verir; fazlası 429 alır. Tam engel değildir:
     * meşru kullanıcı birkaç saniye bekleyip girer, saldırganın hacmi kullanılamaz hâle gelir.
     */
    private Decision authYavaslatma(String identity, RiskBand band, long windowSeconds, long nowMs) {
        int count = counter.hit("auth-rate:" + identity, nowMs, windowSeconds * 1000);
        if (count > 1) {
            return new Decision(Action.THROTTLE, band, windowSeconds, MSG_AUTH_SLOW);
        }
        return Decision.allow(band);
    }
}