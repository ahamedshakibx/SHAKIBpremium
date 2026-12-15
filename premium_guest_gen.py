"""
Premium Guest Account Generator & In-Game Action Engine (extracted from mini.py)
Supports:
- Fast OAuth Guest Register + Token Grant + MajorRegister + MajorLogin + ChooseRegion + GetLoginData
- Auto Bio update (Admin-configured bot_bio)
- Homer Skill + ClaimAvatarProficiencyAward + ChooseHeadPic (Avatar)
- Emote Equip
- Thread-safe batch generation for app.py (Guild join handled by br_engine.py)
"""
import hmac
import hashlib
import string
import random
import json
import base64
import re
import uuid
import time
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
import urllib3
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

urllib3.disable_warnings()

try:
    from google_play_scraper import app as play_scraper
except Exception:
    play_scraper = None

REGION_LANG_MAP = {
    "ME": "ar", "IND": "hi", "ID": "id", "VN": "vi", "TH": "th", "BD": "bn",
    "PK": "ur", "TW": "zh", "RU": "ru", "SAC": "es", "BR": "pt", "NA": "pt",
    "SG": "en", "US": "en",
}
REGION_ALIASES = {"BD": ["BD"], "IND": ["IND", "IN"]}

_SUP = {
    "0": "\u2070", "1": "\u00B9", "2": "\u00B2", "3": "\u00B3",
    "4": "\u2074", "5": "\u2075", "6": "\u2076", "7": "\u2077",
    "8": "\u2078", "9": "\u2079",
}
PASSWORD_PREFIX = "SHAKIB_"

AES_KEY = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
AES_IV = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])

FALLBACK_APP_VERSION = "1.134.14"
FALLBACK_RELEASE_VERSION = "OB55"
FALLBACK_API_BASE = "https://100067.connect.garena.com"
FALLBACK_MAJOR_BASE = "https://loginbp.ppmainecoonghj.com"
API_HEX_KEY = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"

SKILL_HOMOR = 5506
CLAIM_AVATAR_DATA = bytes.fromhex("27 D2 78 C5 57 91 4A 29 99 12 90 FC 2D C8 F6 D2")
CHOOSE_HEADPIC_DATA = bytes.fromhex("9B B7 A3 17 CD 23 52 54 FE D7 1E C2 EB A1 E7 18")
EMOTE_DATA = bytes.fromhex("CA F6 83 22 2A 25 C7 BE FE B5 1F 59 54 4D B3 13")

REG_HEADERS = {
    "Connection": "Keep-Alive",
    "Accept": "application/json",
    "Accept-Encoding": "gzip",
    "Content-Type": "application/json; charset=utf-8",
    "Host": "100067.connect.garena.com",
}
COOKIE = (
    "datadome=y23Z3X17pgkMHEt5zY8dqxC6BIf7WJMgC0RXNbqifHT7t9zajKe_hegFb1Ie9_7Jix"
    "Xpz7FRGVodOn~mWPk_NrqIIhUOXDYqKOahzoRQcyEy77GWEMcdA9_MqPJeM5qv"
)
MAJOR_HEADERS = {
    "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
    "Accept-Encoding": "deflate, gzip",
    "X-GA-SV": "1789535859",
    "Authorization": "Bearer",
    "X-GA": "v1 1",
    "ReleaseVersion": FALLBACK_RELEASE_VERSION,
    "Content-Type": "application/octet-stream",
    "X-Unity-Version": "2018.4.12f1",
}

_XOR_KEYSTREAM = bytes([
    0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37, 0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37,
    0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37, 0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30,
])

FIELD_22 = bytes.fromhex(
    "4747524501010100620200001052aa0d669c6a368f08338060d2ee0690053af84a41edcd3558556ec10f24f4"
    "6c93ac64ca41a16732c46a2cb071246a79b8929032f9e1b6f4ef331bd53cabf29b09b97349a46e9863c0314e"
    "1a0d80819fef8aabf03876b3d037db354a7ccb5c1bce96411fb3753f6f50e44c69c4ed617fa30efb8ffc0517"
    "ff2f636739be1f304d999cfd6fd48bf69454199794c3dc88f55a4bdbd66534d5a061359cdfd1fb680cd37918"
    "df9fdb3cf7d80067b0a3506c90063cf62b2ccec11e23913a2fd7c4ef091331967bb518a5ad1e551146b90821"
    "be800883abadde39d6c80a5d798611466c748f075481806c5842ce45e6bd4e3368ec08fe2ec41ceb880cd862"
    "49eb71693f79f0bccf9e590c3fae12519fe08c7a1905d0927690109e0df28574bb14847225db1a59230e6662"
    "ed7730e15ff9a6c815cb41b420edeada735a4b03e181037c37c2c850257311df2f07b0a56e759372cbd0268e"
    "3f13a292ee4373e38ab5096e0342a5e0d7fec6da2bbc265d74baadd2b24ee4f74862f82c21d6694bac53f8ce"
    "80312a30068a6276a641c19b11d0305c6fe2f531ac7de578b29f543697f5c73663e6f23aa15277b6122dcd4d"
    "4171e38f9ac0b173f39c58416a16c5c1f4a35acd065ce78f449cf538a249339e763272d458e4ed86c976591a"
    "9c066b3a37111e44091eb6b5a795249f3e5145db022a6055f2cc675936391312f688f89627845df222a91156"
    "555225be36f9714a0ba50246d0f003bda3c9c1292ab73b4f79635ddd023218eda93a302d79e023404c143965"
    "44a930b98ed54771aca7fec10d095587685b473e81a9619764fad9256529dcd6e911f4f4629612287d4ee3ec"
    "5389f6ec4ec020b0e2aac017232a9197be9e46239ce690fe5d4872b2e98e651510c971667f3aca8b59f3e9d5"
    "0e43"
)


def _make_brand_name(prefix="Sʜᴀᴋɪʙ"):
    base = (str(prefix or "").strip() or "Sʜᴀᴋɪʙ")[:10]
    d = "".join(random.choice(string.digits) for _ in range(5))
    return base + "".join(_SUP[c] for c in d)


def _generate_password():
    s = "".join(random.choice(string.ascii_letters + string.digits) for _ in range(8))
    return f"{PASSWORD_PREFIX}{s}"


def _gen_signature(payload):
    return hmac.new(
        b"2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3",
        payload.encode(),
        hashlib.sha256,
    ).hexdigest()


def _encrypt_bytes(raw_bytes):
    return AES.new(AES_KEY, AES.MODE_CBC, AES_IV).encrypt(pad(raw_bytes, AES.block_size))


def _encode_varint(n):
    if n < 0:
        return b""
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            b |= 0x80
        out.append(b)
        if not n:
            break
    return bytes(out)


def _create_field(fn, v):
    fn = int(fn)
    if isinstance(v, bool):
        return _encode_varint((fn << 3) | 0) + _encode_varint(1 if v else 0)
    if isinstance(v, int):
        return _encode_varint((fn << 3) | 0) + _encode_varint(v)
    if isinstance(v, (str, bytes, bytearray)):
        ev = v.encode() if isinstance(v, str) else bytes(v)
        return _encode_varint((fn << 3) | 2) + _encode_varint(len(ev)) + ev
    if isinstance(v, dict):
        nested = _build_proto(v)
        return _encode_varint((fn << 3) | 2) + _encode_varint(len(nested)) + nested
    if isinstance(v, list):
        out = bytearray()
        for item in v:
            if isinstance(item, dict):
                nested = _build_proto(item)
                out.extend(_encode_varint((fn << 3) | 2) + _encode_varint(len(nested)) + nested)
        return bytes(out)
    return b""


def _build_proto(d):
    return b"".join(_create_field(k, v) for k, v in d.items())


def _dec_varint(data, off):
    r = 0
    s = 0
    while off < len(data):
        b = data[off]
        r |= (b & 0x7F) << s
        off += 1
        if not (b & 0x80):
            return r, off
        s += 7
    return None, off


def _extract_raw_fields(data):
    r = {}
    off = 0
    n = len(data)
    while off < n:
        h, off = _dec_varint(data, off)
        if h is None:
            break
        fn, wt = h >> 3, h & 7
        if wt == 0:
            v, off = _dec_varint(data, off)
            if v is not None:
                r[fn] = v
        elif wt == 2:
            ln, off = _dec_varint(data, off)
            if ln is None or off + ln > n:
                break
            r[fn] = bytes(data[off:off + ln])
            off += ln
        elif wt == 1:
            off += 8
        elif wt == 5:
            off += 4
        else:
            break
    return r


def _dec_proto(data):
    out = {}
    off = 0
    while off < len(data):
        h, off = _dec_varint(data, off)
        if h is None:
            break
        fn, wt = h >> 3, h & 7
        if wt == 0:
            v, off = _dec_varint(data, off)
            if v is not None:
                out[fn] = v
        elif wt == 2:
            ln, off = _dec_varint(data, off)
            if ln is None or off + ln > len(data):
                break
            val = data[off:off + ln]
            off += ln
            try:
                s = val.decode("utf-8")
                out[fn] = s if s else val.hex()
            except UnicodeDecodeError:
                n = _dec_proto(val)
                out[fn] = n if n else val.hex()
        elif wt == 1:
            off += 8
        elif wt == 5:
            off += 4
        else:
            break
    return out


def _extract_major_login(ml_resp):
    if not ml_resp or len(ml_resp) <= 32:
        return None
    cands = [ml_resp[64:], ml_resp] if (len(ml_resp) > 64 and ml_resp[0] != 0x0A) else [ml_resp, ml_resp[64:]]
    for cand in cands:
        if not cand:
            continue
        rf = _extract_raw_fields(cand)
        jb = rf.get(8)
        if isinstance(jb, bytes) and len(jb) > 50:
            ub = rf.get(10)
            return {
                "account_id": rf.get(1) if isinstance(rf.get(1), int) else None,
                "jwt": jb.decode("utf-8", "ignore"),
                "url": ub.decode("utf-8", "ignore") if isinstance(ub, bytes) else None,
                "server_time": rf.get(21) if isinstance(rf.get(21), int) else None,
                "key": rf.get(22),
                "iv": rf.get(23),
            }
    return None


def _build_field_14(open_id):
    ob = open_id.encode("utf-8")
    return bytes([ob[i] ^ _XOR_KEYSTREAM[i % 32] for i in range(len(ob))])


def _make_session():
    s = requests.Session()
    s.verify = False
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    r = Retry(total=0, connect=0, read=0, redirect=0, status=0,
              backoff_factor=0.0, status_forcelist=[], allowed_methods=None)
    ad = HTTPAdapter(max_retries=r, pool_connections=20, pool_maxsize=40)
    s.mount("https://", ad)
    s.mount("http://", ad)
    return s


def check_version(region="BD"):
    region_up = str(region or "BD").upper()
    appv = FALLBACK_APP_VERSION
    if play_scraper:
        try:
            av = play_scraper("com.dts.freefireth").get("version")
            if av:
                appv = av
        except Exception:
            pass

    aliases = REGION_ALIASES.get(region_up, [region_up])
    for reg_code in aliases:
        lang = REGION_LANG_MAP.get(reg_code, "en")
        urls = [
            f"https://version.ggwhitehawk.com/live/ver.php?version={appv}&lang={lang}"
            f"&device=android&channel=android&appstore=googleplay&region={reg_code}"
            f"&whitelist_version=1.3.0&whitelist_sp_version=1.0.0",
            f"https://version.ggwhitehawk.com/live/ver.php?version={appv}&lang=en"
            f"&device=android&channel=android&appstore=googleplay&region=ID"
            f"&whitelist_version=1.3.0&whitelist_sp_version=1.0.0",
        ]
        for url in urls:
            try:
                r = requests.get(url, timeout=6, verify=False)
                if r.status_code != 200:
                    continue
                j = r.json()
                su = (j.get("server_url") or "").strip().rstrip("/")
                if not su:
                    continue
                rel = j.get("latest_release_version") or FALLBACK_RELEASE_VERSION
                rv = j.get("remote_version") or appv
                gops = [u.strip().rstrip("/") for u in j.get("gop_url", "").split(";") if u.strip()]
                gop1 = gops[0] if gops else FALLBACK_API_BASE
                return rel, rv, su, gop1, appv
            except Exception:
                pass
    return (
        FALLBACK_RELEASE_VERSION, FALLBACK_APP_VERSION,
        FALLBACK_MAJOR_BASE, FALLBACK_API_BASE, FALLBACK_APP_VERSION,
    )


def _random_ua(region="BD", appv=FALLBACK_APP_VERSION):
    reg = str(region or "BD").upper()
    if reg in ("IND", "IN"):
        dev = random.choice(["SM-A155F", "SM-S918B", "OnePlus 11", "Xiaomi 13 Pro"])
        return f"GarenaMSDK/4.0.44({dev} ;Android 14;hi;IND;app {appv} 2019118525;)"
    return f"GarenaMSDK/4.0.44(HONOR LGN-LX2 ;Android 15;bn;BD;app {appv} 2019118525;)"


def _get_fast_time_str():
    tz_bd = timezone(timedelta(hours=6))
    return datetime.now(tz_bd).strftime("%Y-%m-%d %H:%M:%S")


def _random_ip(region="BD"):
    if str(region).upper() in ("IND", "IN"):
        a, b = random.choice([(27, 56), (27, 61), (49, 36), (106, 200), (157, 48), (223, 178), (103, 21), (117, 198)])
    else:
        a, b = random.choice([(42, 0), (59, 152), (103, 108), (103, 230), (118, 179), (27, 147), (103, 78), (116, 204)])
    return f"{a}.{b}.{random.randint(1, 254)}.{random.randint(2, 253)}"


def _build_majorlogin_payload(open_id, access_token, region="BD", client_ver=None, platform=None):
    ts_str = _get_fast_time_str()
    reg = str(region or "BD").upper()
    rand_ip = _random_ip(reg)
    rand_ad_id = f"Google|{uuid.uuid4()}"
    p = {}
    ver = client_ver or FALLBACK_APP_VERSION
    if reg in ("IND", "IN"):
        p[3] = ts_str; p[4] = "free fire"; p[5] = 1; p[7] = ver
        p[8] = "Android OS 14 / API-34 (UP1A.231005.007/E156BXXS6AYD4)"
        p[9] = "Handheld"; p[10] = "airtel"; p[11] = "CarrierDataNetwork"
        p[12] = 2340; p[13] = 1080; p[14] = "295"; p[15] = "ARM64 FP ASIMD AES | 2200 | 8"
        p[16] = 5586; p[17] = "Mali-G57 MC2"; p[18] = "OpenGL ES 3.2 v1.r38p1"
        p[19] = rand_ad_id; p[20] = rand_ip; p[21] = "en"; p[22] = str(open_id)
        p[23] = "4"; p[24] = "Handheld"; p[25] = "samsung SM-A155F"; p[26] = "IND"
        p[29] = str(access_token); p[30] = 1; p[41] = "airtel"; p[42] = "4G"
        p[57] = "7428b253defc164018c604a1ebbfebdf"
        p[60] = 108009; p[61] = 3859; p[62] = 5023; p[64] = 3987; p[65] = 108009; p[66] = 3987; p[67] = 108009
        p[70] = 4; p[73] = 3
        p[74] = "/data/app/~~OlJmIW-Yzl-44x2WnJP4Nw==/com.garena.game.ffi-_eDk_pQQMiFk1YUeqwJBvQ==/lib/arm64"
        p[76] = 3
        p[77] = "dd9d4c174e0472d34b7fd34bd5924bc9|/data/app/~~OlJmIW-Yzl-44x2WnJP4Nw==/com.garena.game.ffi-_eDk_pQQMiFk1YUeqwJBvQ==/base.apk"
        p[78] = 3; p[79] = 2; p[81] = "64"; p[83] = "2019121269"; p[85] = 3
        p[86] = "OpenGLES2"; p[87] = 8191; p[88] = 4; p[90] = "Coimbatore"; p[91] = "TN"
        p[92] = 9570; p[93] = "android"
        p[94] = "KqsHT54jON6bxITmlrRyOrXWBqKqZ4BoqPzT/mhtriAfRt2dt7gC8pnAJfj11alcEUA5sD8BshSYQhxXT9RFmU6YzcI1FKK4MwxJcF4+kvelPD1H"
        p[95] = 111207; p[96] = '{"cur_rate":null,"support_etc2":false}'; p[97] = 1
        p[99] = "4"; p[100] = "4"; p[104] = 11921; p[105] = 1
        p[106] = "https://dl-tata.freefireind.in/live/ABHotUpdates/|https://core-tata.freefireind.in/live/ABHotUpdates/|dff941d41e6e3a9e76f05ed71fdc8d87"
        p[107] = "1.6168622e0868ddbd"
    else:
        p[3] = ts_str; p[4] = "free fire"; p[5] = 1; p[7] = ver
        p[8] = "Android OS 15 / API-35 (HONORLGN-L42/9.0.0.226C636E10R2P2)"
        p[9] = "Handheld"; p[10] = "airtel"; p[11] = "CarrierDataNetwork"
        p[12] = 1610; p[13] = 720; p[14] = "272"; p[15] = "ARM64 FP ASIMD AES | 5606 | 8"
        p[16] = 7659; p[17] = "Adreno (TM) 610"
        p[18] = "OpenGL ES 3.2 V@0615.98 (GIT@0c393b63cf, I94e2bd5684, 1746191168) (Date:05/02/25)"
        p[19] = rand_ad_id; p[20] = rand_ip; p[21] = "en"; p[22] = str(open_id)
        p[23] = "8"; p[24] = "Handheld"; p[25] = "HONOR LGN-LX2"; p[26] = "BD"
        p[29] = str(access_token); p[30] = 1; p[41] = "airtel"; p[42] = "2G"
        p[57] = "7428b253defc164018c604a1ebbfebdf"
        p[60] = 105308; p[61] = 77339; p[62] = 2425; p[64] = 77467; p[65] = 105308; p[66] = 77467; p[67] = 105308
        p[73] = 2
        p[74] = "/data/app/~~vedwAbbHwtiShSYZg7WYSg==/com.dts.freefireth-wUl0d9zHDdl9ByuesHW2xQ==/lib/arm64"
        p[76] = 1
        p[77] = "b8e0cd5e295eee42f5860d3c86e483dd|/data/app/~~vedwAbbHwtiShSYZg7WYSg==/com.dts.freefireth-wUl0d9zHDdl9ByuesHW2xQ==/base.apk"
        p[78] = 3; p[79] = 2; p[81] = "64"; p[83] = "2019121229"; p[85] = 3
        p[86] = "OpenGLES2"; p[87] = 4095; p[88] = 8; p[90] = "Dhaka"; p[91] = "C"
        p[92] = 8275; p[93] = "android"
        p[94] = "KqsHTykz1XBsfccARJSxYfdKw6dK6AInm/WiC1b9HlKGY07MKTY1Ox4IlqPSh0HL7zhh8rOXQaA5iQO8RQnaFYqWqVMogItwQCHAtpYtwIyhWJzQ"
        p[95] = 111207; p[96] = '{"cur_rate":[60,90,120],"support_etc2":false}'; p[97] = 1
        p[99] = "4"; p[100] = "4"
        p[102] = bytes.fromhex("4a00124f025c0f0231"); p[103] = 1; p[104] = 44246; p[105] = 1
        p[106] = "https://dl-bs.ggpolarbear.com/live/ABHotUpdates/|https://core-bs.ggpolarbear.com/live/ABHotUpdates/|ac2c27398b1d5d95a4b6b6e04fa94066"
        p[107] = "1.7808b26c4b1c200c"

    if platform is not None:
        try:
            plat_int = int(platform)
            p[23] = str(plat_int)
            p[88] = plat_int
            p[99] = str(plat_int)
            p[100] = str(plat_int)
        except Exception:
            pass
    raw = _build_proto(p)
    try:
        return _encrypt_bytes(raw), rand_ip
    except Exception:
        return raw, rand_ip


def _client_headers(jwt, surl, rel_ver):
    host = surl.replace("https://", "").replace("http://", "").split("/")[0]
    return {
        "authorization": f"Bearer {jwt}",
        "x-ga": "v1 1",
        "content-type": "application/x-www-form-urlencoded",
        "accept-encoding": "deflate, gzip",
        "releaseversion": str(rel_ver),
        "user-agent": "UnityPlayer/2022.3.47f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
        "accept": "*/*",
        "x-unity-version": "2022.3.47f1",
        "host": host,
    }


def apply_bio(session, jwt, surl, rel_ver, bio, max_len=200):
    try:
        clean_bio = str(bio or "").replace("\r\n", "\n").replace("\r", "\n").strip()[:int(max_len or 200)]
        if not clean_bio:
            return False
        data = _encrypt_bytes(_build_proto({2: 17, 8: clean_bio, 9: 1}))
        hdrs = _client_headers(jwt, surl, rel_ver)
        hdrs["user-agent"] = "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)"
        hdrs["x-unity-version"] = "2018.4.12f1"
        hdrs["x-ga-sv"] = str(int(time.time()))
        r = session.post(f"{surl}/UpdateSocialBasicInfo", headers=hdrs, data=data, timeout=12, verify=False)
        return r.status_code == 200
    except Exception:
        return False


def apply_homer_avatar_bundle(session, jwt, surl, rel_ver):
    """Equips Homer skill + ClaimAvatarProficiencyAward + ChooseHeadPic."""
    try:
        hdrs = _client_headers(jwt, surl, rel_ver)
        p1 = _encrypt_bytes(_build_proto({1: 1}))
        r1 = session.post(f"{surl}/GiveAccountNewbieRoles", headers=hdrs, data=p1, timeout=12, verify=False)
        time.sleep(0.25)
        homer_fields = {
            1: {1: 102000037},
            2: {1: 102000037, 2: 50462976, 3: 414929892933512066, 4: 0},
            6: {1: {1: 1, 2: 102000037, 3: {1: 3, 2: SKILL_HOMOR}, 6: "PRESET 1", 7: 1}},
            11: 1,
        }
        p2 = _encrypt_bytes(_build_proto(homer_fields))
        r2 = session.post(f"{surl}/SelectPresetLoadout", headers=hdrs, data=p2, timeout=12, verify=False)
        r3 = session.post(f"{surl}/ClaimAvatarProficiencyAward", headers=hdrs, data=CLAIM_AVATAR_DATA, timeout=12, verify=False)
        r4 = session.post(f"{surl}/ChooseHeadPic", headers=hdrs, data=CHOOSE_HEADPIC_DATA, timeout=12, verify=False)
        return r1.status_code == 200 and r2.status_code == 200 and r3.status_code == 200 and r4.status_code == 200
    except Exception:
        return False


def apply_emote(session, jwt, surl, rel_ver):
    try:
        host = surl.replace("https://", "").replace("http://", "").split("/")[0]
        hdrs = {
            "Accept-Encoding": "gzip",
            "Authorization": f"Bearer {jwt}",
            "Connection": "Keep-Alive",
            "Content-Type": "application/x-www-form-urlencoded",
            "Expect": "100-continue",
            "ReleaseVersion": str(rel_ver),
            "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 9; G011A Build/PI)",
            "X-GA": "v1 1",
            "X-Unity-Version": "2018.4.11f1",
            "Host": host,
        }
        r = session.post(f"{surl}/ChooseEmote", headers=hdrs, data=EMOTE_DATA, timeout=12, verify=False)
        return r.status_code == 200
    except Exception:
        return False


def register_one_premium(region="BD", prefix="Sʜᴀᴋɪʙ", bot_bio="", vc=None, equip_homer_avatar=True, equip_emote=True):
    reg = str(region or "BD").upper()
    lang_reg = REGION_LANG_MAP.get(reg, "en")
    aliases = REGION_ALIASES.get(reg, [reg])

    if vc:
        rel_ver, remote_v, major_base, api_base, appv = vc
    else:
        rel_ver, remote_v, major_base, api_base, appv = (
            FALLBACK_RELEASE_VERSION, FALLBACK_APP_VERSION,
            FALLBACK_MAJOR_BASE, FALLBACK_API_BASE, FALLBACK_APP_VERSION,
        )
    client_ver = remote_v or appv

    session = _make_session()
    try:
        name = _make_brand_name(prefix)
        password = _generate_password()
        ua = _random_ua(reg, appv)
        dev_id = f"02-{uuid.uuid4()}"

        # Step 1: guest:register
        reg_payload = '{"app_id":100067,"client_type":2,"password":"%s","source":2}' % password
        rh = dict(REG_HEADERS)
        rh["Host"] = api_base.replace("https://", "").replace("http://", "").split("/")[0]
        rh["User-Agent"] = ua
        rh["Cookie"] = COOKIE
        rh["Authorization"] = f"Signature {_gen_signature(reg_payload)}"
        r = session.post(f"{api_base}/api/v2/oauth/guest:register", headers=rh, data=reg_payload, timeout=15, verify=False)
        if r.status_code in (429, 503):
            return "RATE_LIMIT"
        if r.status_code != 200:
            return None
        j = r.json()
        if j.get("code") != 0:
            return None
        uid = j["data"]["uid"]

        # Step 2: token:grant
        tok_payload = (
            '{"client_id":100067,"client_secret":"%s","client_type":2,'
            '"device_id":"%s","password":"%s","response_type":"token","uid":%s}'
        ) % (API_HEX_KEY, dev_id, password, uid)
        th = dict(rh)
        th["Authorization"] = f"Signature {_gen_signature(tok_payload)}"
        r = session.post(f"{api_base}/api/v2/oauth/guest/token:grant", headers=th, data=tok_payload, timeout=15, verify=False)
        if r.status_code in (429, 503):
            return "RATE_LIMIT"
        if r.status_code != 200:
            return None
        j = r.json()
        if j.get("code") != 0:
            return None
        access_token = j["data"]["access_token"]
        open_id = j["data"]["open_id"]

        # Step 3: MajorRegister
        proto = _build_proto({
            1: name, 2: access_token, 3: open_id, 5: 102000007, 6: 4, 7: 1, 13: 1,
            14: _build_field_14(open_id), 15: lang_reg, 16: 1, 22: FIELD_22,
        })
        enc_reg = _encrypt_bytes(proto)
        mh = dict(MAJOR_HEADERS)
        mh["User-Agent"] = ua
        mh["ReleaseVersion"] = str(rel_ver)
        mh["X-GA-SV"] = str(int(time.time()))
        mh["Authorization"] = f"Bearer {access_token}"
        r = session.post(f"{major_base}/MajorRegister", headers=mh, data=enc_reg, timeout=15, verify=False)
        if r.status_code != 200:
            return None

        # Step 4: MajorLogin
        enc_login, used_ip = _build_majorlogin_payload(open_id, access_token, region=reg, client_ver=client_ver)
        if not enc_login:
            return None
        r = session.post(f"{major_base}/MajorLogin", headers=mh, data=enc_login, timeout=15, verify=False)
        if r.status_code != 200:
            return None

        parsed = _extract_major_login(r.content)
        if parsed and parsed.get("jwt"):
            token = parsed["jwt"]
            surl = parsed.get("url")
            acc_id = parsed.get("account_id")
            server_time = parsed.get("server_time")
            aes_ak = parsed.get("key")
            iv_i = parsed.get("iv")
        else:
            m = re.search(rb"eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+", r.content)
            if not m:
                return None
            token = m.group(0).decode("utf-8", errors="ignore")
            surl = None
            acc_id = None
            server_time = None
            aes_ak = None
            iv_i = None

        if not surl:
            chosen = None
            ch_hdr = dict(MAJOR_HEADERS)
            ch_hdr["User-Agent"] = ua
            ch_hdr["ReleaseVersion"] = str(rel_ver)
            ch_hdr["X-GA-SV"] = str(int(time.time()))
            ch_hdr["Authorization"] = f"Bearer {token}"
            for reg_try in aliases:
                cr_enc = _encrypt_bytes(_build_proto({1: reg_try}))
                cr = session.post(f"{major_base}/ChooseRegion", headers=ch_hdr, data=cr_enc, timeout=15, verify=False)
                if cr.status_code == 200:
                    chosen = reg_try
                    break
            if not chosen:
                return None
            time.sleep(0.3)
            r2 = session.post(f"{major_base}/MajorLogin", headers=mh, data=enc_login, timeout=15, verify=False)
            p2 = _extract_major_login(r2.content) if r2.status_code == 200 else None
            if p2 and p2.get("url"):
                token = p2.get("jwt") or token
                surl = p2["url"]
                acc_id = p2.get("account_id") or acc_id
                server_time = p2.get("server_time") or server_time
                aes_ak = p2.get("key") or aes_ak
                iv_i = p2.get("iv") or iv_i
            else:
                return None

        if not surl.startswith(("http://", "https://")):
            surl = "https://" + surl
        surl = surl.rstrip("/")

        # Step 5: GetLoginData (In-Game Verify)
        gld_hdr = dict(MAJOR_HEADERS)
        gld_hdr["User-Agent"] = ua
        gld_hdr["ReleaseVersion"] = str(rel_ver)
        gld_hdr["X-GA-SV"] = str(int(time.time()))
        gld_hdr["Authorization"] = f"Bearer {token}"
        gr = session.post(f"{surl}/GetLoginData", headers=gld_hdr, data=enc_login, timeout=15, verify=False)
        if gr.status_code != 200 or not gr.content:
            return None

        ld = None
        for off in [0, 64, 48, 32, 80, 16, 128, 8, 96]:
            if off >= len(gr.content):
                continue
            c = _dec_proto(gr.content[off:])
            if c and len(c) >= 3:
                ld = c
                break
        if not ld:
            return None

        try:
            level = int(ld.get(6, 1) or 1)
        except Exception:
            level = 1
        try:
            exp = int(ld.get(7, 0) or 0)
        except Exception:
            exp = 0
        acc_id = acc_id or ld.get(1) or ld.get(5)
        func_addrs = ld.get(14) if isinstance(ld.get(14), str) else ""
        info_addrs = ld.get(32) if isinstance(ld.get(32), str) else ""

        if not acc_id:
            try:
                pb = token.split(".")[1]
                pad_ = "=" * (4 - len(pb) % 4)
                dj = json.loads(base64.urlsafe_b64decode(pb + pad_))
                acc_id = dj.get("account_id") or dj.get("external_id") or dj.get("uid")
            except Exception:
                acc_id = None
        if not acc_id:
            return None

        # Step 6: In-game actions using the same JWT (Bio + Homer/Avatar + Emote)
        actions = {}
        if str(bot_bio or "").strip():
            actions["bio"] = apply_bio(session, token, surl, rel_ver, bot_bio)
        if equip_homer_avatar:
            actions["homer_avatar"] = apply_homer_avatar_bundle(session, token, surl, rel_ver)
        if equip_emote:
            actions["emote"] = apply_emote(session, token, surl, rel_ver)

        return {
            "uid": str(uid),
            "password": password,
            "account_id": str(acc_id),
            "name": name,
            "region": reg,
            "level": level,
            "exp": exp,
            "ip": used_ip,
            "device_id": dev_id,
            "access_token": access_token,
            "jwt_token": token,
            "token": token,
            "server_url": surl,
            "functional_addrs": func_addrs,
            "informational_addrs": info_addrs,
            "server_time": int(server_time or time.time()),
            "aes_ak": aes_ak.hex() if isinstance(aes_ak, (bytes, bytearray)) else (aes_ak or ""),
            "iv_i": iv_i.hex() if isinstance(iv_i, (bytes, bytearray)) else (iv_i or ""),
            "actions": actions,
        }
    except Exception:
        return None
    finally:
        try:
            session.close()
        except Exception:
            pass


def generate_premium_batch(count=4, region="BD", prefix="Sʜᴀᴋɪʙ", bot_bio="", callback=None):
    vc = check_version(region)
    if callback:
        callback(f"✨ [PREMIUM GEN] Creating {count} accounts (Region: {region}, Homer+Avatar+Emote" + ("+Bio" if bot_bio else "") + ")...")

    results = []
    max_workers = max(1, min(count, 4))

    def _task():
        for attempt in range(4):
            res = register_one_premium(
                region=region,
                prefix=prefix,
                bot_bio=bot_bio,
                vc=vc,
                equip_homer_avatar=True,
                equip_emote=True,
            )
            if isinstance(res, dict):
                return res
            if res == "RATE_LIMIT":
                time.sleep(3.0 * (attempt + 1))
            else:
                time.sleep(0.5)
        return None

    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futs = [ex.submit(_task) for _ in range(count)]
        for fut in as_completed(futs):
            acc = fut.result()
            if isinstance(acc, dict):
                results.append(acc)
                if callback:
                    act = acc.get("actions", {})
                    tags = []
                    if "bio" in act:
                        tags.append("Bio✔" if act["bio"] else "Bio✘")
                    if act.get("homer_avatar"):
                        tags.append("Avatar+Homer✔")
                    if act.get("emote"):
                        tags.append("Emote✔")
                    tag_str = f" ({', '.join(tags)})" if tags else ""
                    callback(f"✅ [PREMIUM] Account {len(results)}/{count}: {acc['name']} (UID: {acc['uid']}){tag_str}")
    return results


def _inspect_garena_access_token(session, access_token):
    tok = str(access_token or "").strip()
    if not tok:
        return {"ok": False, "error": "Access Token is required."}
    try:
        r = session.get(
            f"{FALLBACK_API_BASE}/oauth/token/inspect",
            params={"token": tok},
            timeout=12,
            verify=False,
        )
        if r.status_code == 200:
            data = r.json()
            if isinstance(data, dict) and data.get("open_id") and not data.get("error"):
                return {
                    "ok": True,
                    "open_id": str(data["open_id"]),
                    "platform": data.get("platform", 4),
                    "uid": data.get("uid"),
                }
            err_msg = (data.get("error") or data.get("message") or "Invalid Access Token") if isinstance(data, dict) else "Invalid Access Token"
            return {"ok": False, "error": f"Token rejected: {err_msg}"}
        return {"ok": False, "error": f"Garena token inspect failed (HTTP {r.status_code})."}
    except Exception as e:
        return {"ok": False, "error": f"Token inspect error: {e}"}


def login_with_access_token(access_token, region="BD"):
    reg = str(region or "BD").upper()
    session = requests.Session()
    insp = _inspect_garena_access_token(session, access_token)
    if not insp.get("ok"):
        return insp

    open_id = insp["open_id"]
    platform = insp.get("platform", 4)
    vc = _fetch_version_and_urls(session, reg)
    rel_ver = vc["release_version"]
    client_ver = vc["app_version"]
    major_base = vc["major_url"]
    ua = _random_ua(reg, client_ver)

    enc_login, _ = _build_majorlogin_payload(open_id, access_token, region=reg, client_ver=client_ver, platform=platform)
    if not enc_login:
        return {"ok": False, "error": "Failed to build login payload."}

    mh = dict(MAJOR_HEADERS)
    mh["User-Agent"] = ua
    mh["ReleaseVersion"] = str(rel_ver)
    mh["X-GA-SV"] = str(int(time.time()))
    mh["Authorization"] = f"Bearer {access_token}"

    try:
        r = session.post(f"{major_base}/MajorLogin", headers=mh, data=enc_login, timeout=15, verify=False)
    except Exception as e:
        return {"ok": False, "error": f"MajorLogin connection error: {e}"}

    if r.status_code != 200:
        return {"ok": False, "error": f"MajorLogin failed (HTTP {r.status_code}). Token may be expired."}

    parsed = _extract_major_login(r.content)
    if not parsed or not parsed.get("jwt"):
        m = re.search(rb"eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+", r.content)
        if not m:
            return {"ok": False, "error": "Could not extract session JWT. Token may be expired or invalid."}
        jwt_tok = m.group(0).decode("utf-8", errors="ignore")
        surl = None
        acc_id = insp.get("uid")
    else:
        jwt_tok = parsed["jwt"]
        surl = parsed.get("url")
        acc_id = parsed.get("account_id") or insp.get("uid")

    if not surl:
        return {"ok": False, "error": "Account server URL not returned (unregistered or invalid region)."}
    if not surl.startswith(("http://", "https://")):
        surl = "https://" + surl
    surl = surl.rstrip("/")

    # Optional GetLoginData to read nickname
    nickname = None
    try:
        gld_hdr = dict(MAJOR_HEADERS)
        gld_hdr["User-Agent"] = ua
        gld_hdr["ReleaseVersion"] = str(rel_ver)
        gld_hdr["X-GA-SV"] = str(int(time.time()))
        gld_hdr["Authorization"] = f"Bearer {jwt_tok}"
        gr = session.post(f"{surl}/GetLoginData", headers=gld_hdr, data=enc_login, timeout=12, verify=False)
        if gr.status_code == 200 and gr.content:
            m_nick = re.findall(rb"[\x20-\x7e]{3,20}", gr.content)
            # We'll enrich via player-info API in app.py if available
    except Exception:
        pass

    return {
        "ok": True,
        "session": session,
        "jwt": jwt_tok,
        "surl": surl,
        "rel_ver": rel_ver,
        "uid": str(acc_id or ""),
        "open_id": open_id,
        "platform": platform,
        "region": reg,
        "nickname": nickname,
    }


def update_bio_with_access_token(access_token, bio, region="BD"):
    clean_bio = str(bio or "").replace("\r\n", "\n").replace("\r", "\n").strip()[:500]
    if not clean_bio:
        return {"ok": False, "error": "Bio text cannot be empty."}
    res = login_with_access_token(access_token, region=region)
    if not res.get("ok"):
        return res
    ok = apply_bio(res["session"], res["jwt"], res["surl"], res["rel_ver"], clean_bio, max_len=500)
    if not ok:
        return {"ok": False, "error": "Garena server rejected the bio update."}
    return {
        "ok": True,
        "uid": res.get("uid", ""),
        "region": res.get("region", region),
        "bio": clean_bio,
    }
