package com.hakkitaygun.unilink.common.util;

import com.hakkitaygun.unilink.user.entity.User;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

/**
 * Giriş denemesinde hangi hesabın hedeflendiğini e-postayı saklamadan işaretler.
 * SHA-256 özeti 64 karakter hex üretir; security_events.login_identifier_hash tam bu uzunlukta.
 */
public final class LoginIdentifier {

    private LoginIdentifier() {
    }

    public static String hash(String email) {
        String normalized = User.normalizeEmail(email);
        if (normalized == null || normalized.isBlank()) {
            return null;
        }
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] bytes = digest.digest(normalized.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(bytes);
        } catch (NoSuchAlgorithmException ex) {
            return null;   // olay kaydı hiçbir koşulda isteği bozmamalı
        }
    }
}