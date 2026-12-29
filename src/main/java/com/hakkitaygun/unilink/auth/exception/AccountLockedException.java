package com.hakkitaygun.unilink.auth.exception;

import com.hakkitaygun.unilink.common.exception.ApiException;
import lombok.Getter;
import org.springframework.http.HttpStatus;

/**
 * Hedeflenen hesaba çok sayıda hatalı giriş yapıldığı için geçici kilit.
 *
 * <p>Kilit hesaba bağlıdır, isteği atan adrese değil: ortak bir IP'den giren başka
 * kullanıcılar etkilenmez. Kilitliyken doğru parola da kabul edilmez, aksi hâlde
 * kaba kuvvetin son adımı durdurulamazdı.
 */
@Getter
public class AccountLockedException extends ApiException {

    private final long retryAfterSeconds;

    public AccountLockedException(long retryAfterSeconds) {
        super(HttpStatus.TOO_MANY_REQUESTS,
                "Bu hesaba çok sayıda hatalı giriş yapıldı. Lütfen bir süre sonra tekrar deneyin.");
        this.retryAfterSeconds = retryAfterSeconds;
    }
}
