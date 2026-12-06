package com.hakkitaygun.unilink.security.risk;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;

@Component
public class RiskScoreStore {

    private static final double BLOCK_THRESHOLD = 80;

    /**
     * Puanın hangi katmandan geldiği. YALNIZCA gösterim/atıf içindir:
     * karar yolu (score, band, engel) bu bilgiden etkilenmez.
     */
    public enum Source { RULE, ML }

    private record State(double score, double ruleScore, double mlScore,
                         long updatedAtMs, long blockedUntilMs) {
    }

    private final ConcurrentHashMap<String, State> states = new ConcurrentHashMap<>();

    private final double halfLifeMinutes;
    private final long holdSeconds;
    private final double blockMinutes;

    public RiskScoreStore(
            @Value("${app.security.risk.half-life-minutes:10}") double halfLifeMinutes,
            @Value("${app.security.risk.hold-seconds:60}") long holdSeconds,
            @Value("${app.security.risk.block-minutes:15}") double blockMinutes) {
        this.halfLifeMinutes = halfLifeMinutes;
        this.holdSeconds = holdSeconds;
        this.blockMinutes = blockMinutes;
    }

    /** Kural kaynaklı puan ekler. Davranışı değişmedi; kural motoru bunu çağırmaya devam eder. */
    public double add(String identity, double points, long nowMs) {
        return add(identity, points, nowMs, Source.RULE);
    }

    /**
     * Puan ekler (üst sınır 100) ve yeni puanı döner. 80'e ulaşınca geçici engel damgası konur.
     * source yalnızca katkı sayaçlarını ayırmak için kullanılır; dönen puan ve engel kararı
     * kaynaktan bağımsız olarak eskisiyle aynı şekilde hesaplanır.
     */
    public double add(String identity, double points, long nowMs, Source source) {
        return states.compute(identity, (key, old) -> {
            double current = old == null ? 0 : decay(old, nowMs);
            double updated = Math.min(100, current + points);
            long blockedUntil = old == null ? 0 : old.blockedUntilMs();
            if (updated >= BLOCK_THRESHOLD && blockedUntil <= nowMs) {
                blockedUntil = nowMs + (long) (blockMinutes * 60_000);
            }

            // Katkı sayaçları: karar yolunun dışında, aynı sönümleme kuralıyla taşınır.
            double rule = old == null ? 0 : decayValue(old.ruleScore(), old.updatedAtMs(), nowMs);
            double ml = old == null ? 0 : decayValue(old.mlScore(), old.updatedAtMs(), nowMs);
            if (source == Source.ML) {
                ml = Math.min(100, ml + points);
            } else {
                rule = Math.min(100, rule + points);
            }

            return new State(updated, rule, ml, nowMs, blockedUntil);
        }).score();
    }

    public double get(String identity, long nowMs) {
        State state = states.get(identity);
        return state == null ? 0 : decay(state, nowMs);
    }

    /** Engel bitiş zamanı (ms); engelli değilse 0. */
    public long blockedUntil(String identity, long nowMs) {
        State state = states.get(identity);
        return state == null || state.blockedUntilMs() <= nowMs ? 0 : state.blockedUntilMs();
    }

    /** Puan eşiğin altına inene kadar gereken saniye (tutma süresi dahil). */
    public long secondsUntilBelow(String identity, double threshold, long nowMs) {
        State state = states.get(identity);
        if (state == null) {
            return 0;
        }
        double score = get(identity, nowMs);
        if (score < threshold) {
            return 0;
        }
        double holdLeft = Math.max(0, holdSeconds * 1000 - (nowMs - state.updatedAtMs())) / 1000.0;
        double decayMinutes = halfLifeMinutes * (Math.log(score / threshold) / Math.log(2));
        return (long) Math.ceil(holdLeft + decayMinutes * 60) + 1;
    }

    /** Tutma süresi bitmeden azalma yok; sonrasında yarı ömürle üstel azalma. */
    private double decay(State state, long nowMs) {
        return decayValue(state.score(), state.updatedAtMs(), nowMs);
    }

    private double decayValue(double value, long updatedAtMs, long nowMs) {
        double elapsedMs = Math.max(0, nowMs - updatedAtMs - holdSeconds * 1000);
        double minutes = elapsedMs / 60_000.0;
        return value * Math.pow(0.5, minutes / halfLifeMinutes);
    }

    @Scheduled(fixedDelay = 60_000, initialDelay = 60_000)
    public void evictLow() {
        long now = System.currentTimeMillis();
        states.entrySet().removeIf(entry ->
                entry.getValue().blockedUntilMs() <= now && decay(entry.getValue(), now) < 1.0);
    }

    /** Şu an skoru anlamlı (>=1) ya da engelli tüm istemcilerin anlık görüntüsü; yüksekten düşüğe sıralı. */
    public List<RiskSnapshot> snapshot(long nowMs) {
        List<RiskSnapshot> out = new ArrayList<>();
        states.forEach((id, st) -> {
            double score = decay(st, nowMs);
            boolean blocked = st.blockedUntilMs() > nowMs;
            if (score >= 1.0 || blocked) {
                out.add(new RiskSnapshot(id,
                        round2(score),
                        round2(decayValue(st.ruleScore(), st.updatedAtMs(), nowMs)),
                        round2(decayValue(st.mlScore(), st.updatedAtMs(), nowMs)),
                        RiskBand.of(score).name(),
                        blocked ? st.blockedUntilMs() : 0));
            }
        });
        out.sort((a, b) -> Double.compare(b.score(), a.score()));
        return out;
    }

    private static double round2(double value) {
        return Math.round(value * 100.0) / 100.0;
    }

    /**
     * score = karar için kullanılan puan (100 tavanlı).
     * ruleScore / mlScore = aynı puana hangi katmanın ne kadar katkı verdiği.
     * Tavan nedeniyle ruleScore + mlScore toplamı score'dan büyük olabilir; bunlar atıf içindir, aritmetik için değil.
     */
    public record RiskSnapshot(String identity, double score, double ruleScore, double mlScore,
                               String band, long blockedUntilMs) {
    }
}
