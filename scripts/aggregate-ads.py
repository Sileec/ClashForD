#!/usr/bin/env python3
"""Prototype: self-aggregate ad/privacy rule lists from upstream sources.

Replaces the blackmatrix7 dependency for AdvertisingLite and Privacy.
Sources (all verified live 2026-11-13):
  Privacy:        ACL4SSR BanEasyPrivacy.list + skk.moe reject-drop/no-drop.conf
                  (classical + IP only; domain rules fold into
                  AdvertisingLite since phase-2 dedup 2026-12-16)
  AdvertisingLite: ACL4SSR BanAD.list + BanProgramAD.list + BanEasyList.list
                  + BanEasyListChina.list + Privacy domain rules
                  (+ optional anti-AD anti-ad-domains.txt, --with-anti-ad)

Outputs (mihomo formats, same shape as the current BM7-derived files):
  <name>.yaml          classical yaml (all rule types)
  <name>_Domain.yaml   domain yaml (DOMAIN + DOMAIN-SUFFIX only, for MRS)

Design notes:
- Parsers handle Clash .list, Surge .conf (TYPE,value lines) and plain
  domain lists (anti-AD: one domain per line -> DOMAIN-SUFFIX).
- Junk dropped: skk.moe canary domain 7h15.ru1353t.1s.m4d3.by.5ukk4w.skk.moe
  (a deliberate test entry, not a real ad domain) and DOMAIN-SUFFIX,null.
- Dedup with suffix subsumption: if suffix .example.com exists, exact
  example.com and any *.example.com suffixes under it are redundant.
- filter-alibaba logic is applied to AdvertisingLite (drop *.alicdn.com
  except the 6 KEEP subdomains), same as the current pipeline.
"""

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

CANARY = "7h15.ru1353t.1s.m4d3.by.5ukk4w.skk.moe"

# Alibaba CDN: keep only known ad subdomains (same as filter-alibaba.py).
ALIBABA_KEEP = {
    "alimama.alicdn.com",
    "aecpm.alicdn.com",
    "afp.alicdn.com",
    "afpmm.alicdn.com",
    "atanx2.alicdn.com",
    "unidesk.alicdn.com",
}

DOMAIN_TYPES = {"DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD", "DOMAIN-WILDCARD"}
IP_TYPES = {"IP-CIDR", "IP-CIDR6", "IP-ASN"}


def normalize_domain(value: str) -> str:
    value = value.strip().strip("'\"").lower().rstrip(".")
    if value.startswith("+."):
        value = value[2:]
    elif value.startswith("."):
        value = value[1:]
    return value


def parse_typed_file(path: Path):
    """Parse Clash .list / Surge .conf: TYPE,value lines. Yields (type, value)."""
    rules = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("//"):
            continue
        # Surge conf may carry trailing options after the value; keep first two fields.
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 2:
            continue
        rtype = parts[0].upper()
        value = parts[1]
        if rtype in DOMAIN_TYPES:
            value = normalize_domain(value)
            if not value or value == "null" or value == CANARY:
                continue
        elif rtype in IP_TYPES:
            value = value.strip()
            if not value:
                continue
        else:
            continue
        rules.append((rtype, value))
    return rules


def parse_plain_domains(path: Path):
    """Parse anti-AD style plain domain list: one domain per line -> SUFFIX."""
    rules = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        domain = normalize_domain(line)
        if not domain or domain == CANARY:
            continue
        rules.append(("DOMAIN-SUFFIX", domain))
    return rules


# fmz200 wool_scripts blockAds.plugin intake (reviewed 2026-12-10).
# The plugin's [Rule] section is a per-app curated REJECT list, but it also
# rejects functional hosts (core APIs, Safe Browsing, payment/push infra)
# that are tolerable in Loon's MITM context yet would break apps under
# mihomo's all-or-nothing domain REJECT. WOOL_DROP holds those back;
# re-review when the plugin adds new app groups.
WOOL_DROP = {
    "api.iqiyi.com", "launch.apple.com", "qwapi.apple.com",
    "proxy.safebrowsing.apple", "token.safebrowsing.apple",
    "safebrowsing.apple", "safebrowsing.g.applimg.com",
    "safebrowsing.googleapis.com", "lc.map.baidu.com", "dns.google",
    "api.biliapi.com", "app.biliapi.com", "api.biliapi.net",
    "app.biliapi.net", "aboard.apilocate.amap.com", "apiinit.amap.com",
    "icloud-amap.com", "fonts.gstatic.cn", "api.jr.mi.com",
    "open.ximalaya.com", "upos-app.ximalaya.com", "switch.cup.com.cn",
    "tysdk.95516.com", "navigis.uc.cn", "order.sm.cn",
    "access.open.uc.cn", "emoji.uc.cn", "voice-service.uc.cn",
    "v.uc.cn", "coral.uc.cn", "cartoonapi.uc.cn",
    "umessage-online-zb.uc.cn", "api.c.uc.cn", "cms.uc.cn",
    "feedback.uc.cn", "holmeshelptest.uc.cn", "ucdc-upaas.uc.cn",
    "aid.m.taobao.com", "r1.ykimg.com", "fans.m.tmall.com",
    "lobmuc.cn", "docer.com", "iciba.com", "v2.hunantv.com",
    "pp-cdnfile2pcdn.msstatic.com", "huyafile.msstatic.com",
    "livewebbs2.msstatic.com", "business.msstatic.com",
    "ddfs-public.ddimg.mobi", "msync-im1-vip6-std.easemob.com",
    "security-lq.snssdk.com", "amsweb-cdn-gz-1258344696.file.myqcloud.com",
    "wallpaper-1258344696.file.myqcloud.com",
    "push-service-ios.sginput.qq.com", "cdn.soulapp.cn", "truste.com",
    "rumble.com", "partner.uc.cn", "uczzd.cn", "ranfenghd.com",
    "rhdc-acs.youku.com", "apiv4-iyes.youku.com", "amdc.m.youku.com",
    "et.ykccn.com", "appcloud.zhihu.com", "image.box.xiaomi.com",
    "tpns.qq.com", "info4.video.qq.com", "info6.video.qq.com",
    "qzs.qq.com", "l.qq.com", "tosv.byted.org", "tosv.boe.byted.org",
    "frontier-aweme-hl.snssdk.com", "frontier-aweme.snssdk.com",
    "frontier-quic-test.bytedance.com", "i-lq.snssdk.com",
    "is-lq.snssdk.com", "ug-sinfonlinea.bytedance.com",
    "v6-novelapp.ixigua.com", "novelapp.ixigua.com",
    "default.ixigua.com", "jdqd.jd.com", "qiyukf.com",
    "apis.alenable.com", "rc-topic-api.bz.mgtv.com",
    "lf9-cdn-tos.bytegecko.com", "normal-lq.zijieapi.com",
    "m.suning.com", "searchrecommend.kugou.com", "c1img.ali.kugou.com",
    "kgstaticdlbssdlbig.tx.kugou.com", "medicine.lanjiyin.com.cn",
    "me.api.moji.com", "insurance.lianwifi.com", "config.y5en.com",
    "mpos-pic.helipay.com", "ossp.voicecloud.cn", "api.freed.so",
    "pc.suishenyun.net", "v0-client-lz.rili.cn", "img1.czb365.com",
}

# Plugin KEYWORD entries kept as keywords (ad-tech substring tokens).
# Hostname-shaped keywords are converted to DOMAIN-SUFFIX instead;
# other keywords are dropped.
WOOL_KEYWORD_KEEP = {
    "in-page-push", "pangolin-sdk-toutiao", "pglstatp-toutiao",
    "asiad.byteactivity", "adform", "mathtag", "dtscout", "umeng",
    "-ad-sign.byteimg.com", "-ad.byteoversea.com", "-tos.pstatp.com",
}

_DOMAIN_RE = re.compile(
    r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")


def _wool_dropped(domain: str) -> bool:
    labels = domain.split(".")
    return any(".".join(labels[i:]) in WOOL_DROP
               for i in range(len(labels) - 1))


def parse_wool_plugin(path: Path):
    """Parse fmz200 blockAds.plugin [Rule] section (REJECT family only)."""
    rules = []
    in_rule = False
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if line == "[Rule]":
            in_rule = True
            continue
        if in_rule and line.startswith("["):
            break
        if not in_rule or not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 3:
            continue
        rtype, value, policy = parts[0].upper(), parts[1], parts[2].upper()
        if policy not in ("REJECT", "REJECT-DROP", "REJECT-NO-DROP"):
            continue
        if rtype in ("DOMAIN", "DOMAIN-SUFFIX"):
            value = normalize_domain(value)
            if not _DOMAIN_RE.match(value) or not value.rsplit(".", 1)[-1].isalpha():
                continue
            if _wool_dropped(value):
                continue
            rules.append((rtype, value))
        elif rtype == "DOMAIN-KEYWORD":
            kw = value.strip().lower()
            if kw in WOOL_KEYWORD_KEEP:
                rules.append(("DOMAIN-KEYWORD", kw))
            elif _DOMAIN_RE.match(kw) and kw.rsplit(".", 1)[-1].isalpha():
                if not _wool_dropped(kw):
                    rules.append(("DOMAIN-SUFFIX", kw))
    return rules


def parse_typed_file_wool_filtered(path: Path):
    """parse_typed_file + WOOL_DROP functional-host holdback.

    Used for BanProgramAD.list (phase-2 dedup, 2026-12-16): its unique
    entries l.qq.com / m.uczzd.cn are functional hosts the wool review
    already held back; merging the list must not re-reject them.
    """
    rules = parse_typed_file(path)
    # IP entries duplicate BanProgramAD_ip.mrs (kept as its own provider).
    rules = [(t, v) for t, v in rules if t not in IP_TYPES]
    kept = [(t, v) for t, v in rules
            if t not in ("DOMAIN", "DOMAIN-SUFFIX") or not _wool_dropped(v)]
    held = len(rules) - len(kept)
    if held:
        print(f"  {path.name}: WOOL_DROP held back {held} functional hosts")
    return kept


def dedup_subsumption(rules):
    """Dedup + suffix subsumption. Returns (domain_rules, other_rules).

    domain_rules: list of (type, value) with type in {DOMAIN, DOMAIN-SUFFIX},
    with exact entries covered by a suffix removed, and suffixes covered by
    a broader suffix removed.
    other_rules: KEYWORD / WILDCARD / IP rules, deduped only.
    """
    suffixes = set()
    exacts = set()
    others = set()
    for rtype, value in rules:
        if rtype == "DOMAIN-SUFFIX":
            suffixes.add(value)
        elif rtype == "DOMAIN":
            exacts.add(value)
        else:
            others.add((rtype, value))

    # A suffix is redundant if a broader suffix (one of its parent domains)
    # is also a suffix.
    def covered_by_suffix(domain: str) -> bool:
        labels = domain.split(".")
        for i in range(1, len(labels)):
            if ".".join(labels[i:]) in suffixes:
                return True
        return False

    kept_suffixes = {s for s in suffixes if not covered_by_suffix(s)}
    kept_exacts = {e for e in exacts if e not in kept_suffixes and not covered_by_suffix(e)}
    domain_rules = [("DOMAIN", e) for e in sorted(kept_exacts)]
    domain_rules += [("DOMAIN-SUFFIX", s) for s in sorted(kept_suffixes)]
    return domain_rules, sorted(others)


def apply_alibaba_filter(domain_rules, other_rules):
    """Drop *.alicdn.com except KEEP (AdvertisingLite only)."""
    def keep_domain(domain: str) -> bool:
        if domain == "alicdn.com" or domain.endswith(".alicdn.com"):
            return domain in ALIBABA_KEEP
        return True

    domain_rules = [(t, v) for t, v in domain_rules if keep_domain(v)]
    other_rules = [
        (t, v) for t, v in other_rules
        if t not in DOMAIN_TYPES or keep_domain(v)
    ]
    return domain_rules, other_rules


def write_classical(path: Path, name: str, sources, domain_rules, other_rules):
    """Classical yaml: payload holds ONLY KEYWORD / WILDCARD rules.

    IP rules are split into <name>_IP.yaml (ipcidr, converted to MRS):
    a classical set containing IP-CIDR entries makes mihomo resolve every
    domain that reaches it during rule matching, defeating fake-ip.
    IP sets are referenced with no-resolve instead (verified 2026-12-09).

    This matches BM7's convention: the DOMAIN / DOMAIN-SUFFIX entries live
    in the _Domain file (converted to MRS), while the classical file carries
    the remainder. The header still reports FULL-set counts (BM7 does the
    same: its AdvertisingLite.yaml header says TOTAL 38066 with a 375-line
    payload).
    """
    ip_rules = [(t, v) for t, v in other_rules if t in IP_TYPES]
    other_rules = [(t, v) for t, v in other_rules if t not in IP_TYPES]
    if ip_rules:
        ip_path = path.with_name(f"{name}_IP.yaml")
        ip_lines = [
            f"# NAME: {name}_IP",
            "# AUTHOR: Sileec/ClashForD (self-aggregated)",
            "# BEHAVIOR: ipcidr",
            f"# TOTAL: {len(ip_rules)}",
            "payload:",
        ]
        ip_lines += [f"  - {v}" for _, v in ip_rules]
        ip_path.write_text("\n".join(ip_lines) + "\n", encoding="utf-8")
    counts = {}
    for t, _ in domain_rules + other_rules + ip_rules:
        counts[t] = counts.get(t, 0) + 1
    total = len(domain_rules) + len(other_rules) + len(ip_rules)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        f"# NAME: {name}",
        "# AUTHOR: Sileec/ClashForD (self-aggregated)",
        f"# UPDATED: {now}",
        f"# SOURCES: {', '.join(sources)}",
    ]
    for t in sorted(counts):
        lines.append(f"# {t}: {counts[t]}")
    lines.append(f"# TOTAL: {total}")
    lines.append("payload:")
    for t, v in other_rules:
        lines.append(f"  - {t},{v}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return total


def write_domain(path: Path, name: str, sources, domain_rules):
    counts = {}
    for t, _ in domain_rules:
        counts[t] = counts.get(t, 0) + 1
    total = len(domain_rules)
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        f"# NAME: {name}",
        "# AUTHOR: Sileec/ClashForD (self-aggregated)",
        f"# UPDATED: {now}",
        f"# SOURCES: {', '.join(sources)}",
        "# BEHAVIOR: domain",
    ]
    for t in sorted(counts):
        lines.append(f"# {t}: {counts[t]}")
    lines.append(f"# TOTAL: {total}")
    lines.append("payload:")
    for t, v in domain_rules:
        if t == "DOMAIN":
            lines.append(f"  - '{v}'")
        else:
            # MRS "+." = apex + suffix. Plain ".x" is suffix-only and would
            # lose the apex domain (verified against mihomo 1.19.31).
            lines.append(f"  - '+.{v}'")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return total


def build(name: str, inputs, outdir: Path, alibaba: bool,
          extra_rules=None, extra_label=None, domain_file=True):
    """inputs: list of (path, parser). Returns stats dict.

    extra_rules: pre-parsed (type, value) rules merged into this build
    (phase-2 dedup: Privacy domain rules fold into AdvertisingLite so
    Privacy_Domain.mrs no longer needs its own provider).
    domain_file=False skips writing <name>_Domain.yaml.
    """
    rules = []
    sources = []
    for path, parser in inputs:
        parsed = parser(path)
        print(f"  {path.name}: {len(parsed)} rules")
        rules.extend(parsed)
        sources.append(path.name)
    if extra_rules:
        print(f"  {extra_label}: {len(extra_rules)} rules (merged)")
        rules.extend(extra_rules)
        sources.append(extra_label)
    print(f"  raw total: {len(rules)}")
    domain_rules, other_rules = dedup_subsumption(rules)
    print(f"  after dedup+subsumption: {len(domain_rules)} domain, {len(other_rules)} other")
    if alibaba:
        before = len(domain_rules) + len(other_rules)
        domain_rules, other_rules = apply_alibaba_filter(domain_rules, other_rules)
        print(f"  after alibaba filter: removed {before - len(domain_rules) - len(other_rules)}")
    outdir.mkdir(parents=True, exist_ok=True)
    classical_total = write_classical(
        outdir / f"{name}.yaml", name, sources, domain_rules, other_rules
    )
    domain_total = 0
    if domain_file:
        domain_total = write_domain(
            outdir / f"{name}_Domain.yaml", name, sources, domain_rules
        )
    print(f"  wrote {name}.yaml ({classical_total})"
          + (f" + {name}_Domain.yaml ({domain_total})" if domain_file else ""))
    return {
        "name": name,
        "raw": len(rules),
        "classical": classical_total,
        "domain": domain_total,
        "domain_rules": domain_rules,
        "other_rules": other_rules,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, default=Path(".tmp/ads"))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--with-anti-ad", action="store_true",
                    help="include anti-AD in AdvertisingLite")
    ap.add_argument("--with-nobyda", action="store_true",
                    help="include NobyDa ND-AD in AdvertisingLite (frozen since 2021-02-27,"
                         " but source of ~99%% of BM7 AdLite entries the fresh sources miss)")
    ap.add_argument("--with-wool", action="store_true",
                    help="include fmz200 blockAds.plugin [Rule] REJECT entries"
                         " (WOOL_DROP holds back functional hosts)")
    args = ap.parse_args()

    src = args.src
    print("== Privacy ==")
    privacy = build("Privacy", [
        (src / "BanEasyPrivacy.list", parse_typed_file),
        (src / "reject-drop.conf", parse_typed_file),
        (src / "reject-no-drop.conf", parse_typed_file),
    ], args.out, alibaba=False, domain_file=False)

    # Phase-2 dedup (2026-12-16): Privacy_Domain was 98.6% suffix-covered
    # by AdvertisingLite; fold its domain rules into AdvertisingLite
    # (dedup+subsumption absorbs the overlap, ~575 unique entries survive)
    # and drop the separate provider. WOOL_DROP holdback applies to the
    # merged entries so functional hosts stay un-rejected. Privacy
    # classical (keyword/wildcard) and Privacy_IP keep their providers.
    privacy_domain = [(t, v) for t, v in privacy["domain_rules"]
                      if not _wool_dropped(v)]
    held = len(privacy["domain_rules"]) - len(privacy_domain)
    if held:
        print(f"  Privacy merge: WOOL_DROP held back {held} functional hosts")

    print("== AdvertisingLite ==")
    ad_inputs = [
        (src / "BanAD.list", parse_typed_file),
        # Phase-2 dedup: BanProgramAD_domain.mrs was 99.3% covered;
        # merge its source list instead of syncing the MRS. Unique
        # survivors: f10.baidu.com + keyword omgmtaw (alicdn entries
        # fall to the alibaba filter, l.qq.com/m.uczzd.cn to WOOL_DROP).
        (src / "BanProgramAD.list", parse_typed_file_wool_filtered),
        (src / "BanEasyList.list", parse_typed_file),
        (src / "BanEasyListChina.list", parse_typed_file),
    ]
    if args.with_anti_ad:
        ad_inputs.append((src / "anti-ad-domains.txt", parse_plain_domains))
    if args.with_nobyda:
        ad_inputs.append((src / "NobyDa-AD_Block.txt", parse_plain_domains))
    if args.with_wool:
        ad_inputs.append((src / "blockAds.plugin", parse_wool_plugin))
    build("AdvertisingLite", ad_inputs, args.out, alibaba=True,
          extra_rules=privacy_domain, extra_label="Privacy(domain-merged)")


if __name__ == "__main__":
    main()
