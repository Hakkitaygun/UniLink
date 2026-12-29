package com.hakkitaygun.unilink.security.risk.rule;

import com.hakkitaygun.unilink.security.entity.SecurityEvent;
import com.hakkitaygun.unilink.security.enums.SecurityEventType;
import com.hakkitaygun.unilink.security.risk.RiskHit;
import com.hakkitaygun.unilink.security.risk.RiskRule;
import com.hakkitaygun.unilink.security.risk.SlidingWindowCounter;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import java.util.List;

/**
 * Tek bir HESABA yönelik hatalı giriş yoğunluğu.
 *
 * <p>{@link FailedLoginRule} puanı IP'ye yazar; bu kural ise denenen hesabın kimliğine yazar.
 * Aradaki fark ortak IP'lerde (kampüs NAT, eduroam) önemlidir: kendi parolasını birkaç kez
 * yanlış yazan bir öğrenci yalnızca kendi hesabının sayacını doldurur, aynı adresten giren
 * başkalarını etkilemez. Buna karşılık bir hesaba 50 farklı IP'den saldırılsa bile sayaç dolar.
 *
 * <p>Kimlik olarak e-posta değil SHA-256 özeti kullanılır; olay deposunda da aynı özet tutulur.
 */
@Component
@RequiredArgsConstructor
public class AccountLockoutRule implements RiskRule {

    public static final String PREFIX = "account:";

    private final SlidingWindowCounter counter;

    @Value("${app.security.risk.account-lockout.threshold:5}")
    private int threshold;

    @Value("${app.security.risk.account-lockout.window-seconds:900}")
    private long windowSeconds;

    @Value("${app.security.risk.account-lockout.points:40}")
    private int points;

    @Override
    public List<RiskHit> evaluate(SecurityEvent event) {
        if (event.getEventType() != SecurityEventType.LOGIN_FAILURE) {
            return List.of();
        }
        String hash = event.getLoginIdentifierHash();
        if (hash == null || hash.isBlank()) {
            return List.of();
        }
        String identity = PREFIX + hash;
        int count = counter.hit("account-lockout:" + identity,
                event.getOccurredAt().toEpochMilli(), windowSeconds * 1000);
        if (count % threshold == 0) {
            return List.of(new RiskHit(identity, points, "ACCOUNT_LOCKOUT"));
        }
        return List.of();
    }
}
