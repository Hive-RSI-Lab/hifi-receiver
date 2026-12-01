#!/usr/bin/env python3
"""Fail if a built x509_crt_bundle lacks a root the receiver depends on.

Every board's CA bundle (IDF's full list plus components/hifi/certs/
full_extra_roots.pem, or its common list plus extra_roots.pem) must trust every
chain these hosts can present:
  - hifi.hivelab.ca and the relay: Cloudflare Universal SSL, which issues from
    Let's Encrypt, Google Trust Services or SSL.com (SSL.com cross-signed by Certum)
  - github.com (USERTrust) and its release downloads (ISRG)
  - Spotify (DigiCert, GlobalSign)

Usage: check_bundle.py BUILD/esp-idf/mbedtls/x509_crt_bundle
Bundle format (IDF 4.4 gen_crt_bundle.py): u16 count, then per root
u16 name_len, u16 key_len, the subject's DER, the public key's DER.
"""
import struct
import sys

REQUIRED = {
    "Let's Encrypt": ["ISRG Root X1", "ISRG Root X2"],
    "Google Trust Services": ["GTS Root R1", "GTS Root R2", "GTS Root R3", "GTS Root R4", "GlobalSign Root CA"],
    "SSL.com": ["SSL.com TLS RSA Root CA 2022", "SSL.com TLS ECC Root CA 2022",
                "SSL.com Root Certification Authority RSA", "SSL.com Root Certification Authority ECC",
                "Certum Trusted Network CA"],
    "GitHub": ["USERTrust ECC Certification Authority", "USERTrust RSA Certification Authority"],
    "Spotify": ["DigiCert Global Root G2", "DigiCert Global Root CA"],
}


def subjects(data):
    (count,) = struct.unpack_from(">H", data, 0)
    off, out = 2, []
    for _ in range(count):
        name_len, key_len = struct.unpack_from(">HH", data, off)
        off += 4
        out.append(data[off:off + name_len])
        off += name_len + key_len
    if off != len(data):
        raise SystemExit("check_bundle.py: bundle is %d B but its entries end at %d" % (len(data), off))
    return out


def has_cn(subjs, cn):
    raw = cn.encode()
    # the CN value with its DER length byte before it, so "Certum Trusted
    # Network CA" (length 25) is not matched inside "... CA 2" (length 27)
    needle = bytes([len(raw)]) + raw
    return any(needle in s for s in subjs)


def main():
    data = open(sys.argv[1], "rb").read()
    subjs = subjects(data)
    missing = [(who, cn) for who, cns in REQUIRED.items() for cn in cns if not has_cn(subjs, cn)]
    for who, cn in missing:
        print("check_bundle.py: %s needs %r, which the CA bundle lacks" % (who, cn), file=sys.stderr)
    if missing:
        return 1
    print("CA bundle: %d roots, all %d required ones present" % (len(subjs), sum(map(len, REQUIRED.values()))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
