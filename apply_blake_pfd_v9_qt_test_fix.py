#!/usr/bin/env python3
"""Fix Qt application startup in V9 drawing tests. Does not change PFD code."""
from pathlib import Path
import ast
import base64
import hashlib
import os
import sys
import tempfile
import time
import zlib

ROOT = Path(__file__).resolve().parent
RELATIVE = "tests/user/blake_pfd/test_v9_ridge_rendering.py"
EXPECTED_ORIGINAL = "a8d0462234759dd5a575a9a38a61fb50e3acbbacec8b1bbfefa28851284ac9c6"
EXPECTED_PATCHED = "bd5ebefe7e583e880df1b68e4e0597d93517e533cbb97103bf06a297040368c2"
PAYLOAD = "c-pmB-*ek25Pr{J!T4U}8=uB;6Q}8%ACgO(X0AVyrtK?(#mZ)kK?UU0_t)QokcDF>=eBd2X%)fpvAcZxvF`PHU(bmVd<K6kH3z~Cdk|_y49pBzE3~pCvtn6G=CmPN$#p;P^?FC8(Mz&qZcfCq(#8>C3#lzM6K-9BZD;QBE#U)Of~{BqM~%tt`p%8>J9k}+*6{Aq)OJ1~cYkTA4Zd%dYzFwgWkNYHab>lJQrNt<VDhPC3!qiWTMP@zYGWz-{ET&u|0sv0ZkJv9ncI?I;n>m95r>jc;diG@aauL|XZ=@41fPPb6|-a#9n8)~!vPr&hpor?8*MN(@kK8_U0=Q!^^>J}DWuGrFtg*+0U5m<kdslrv5C8R{1|xFENiBJBk#ph6vWMeJj{gyGWBUA5=uv=Fc*rG>6$R5(ZUceY$e&cMa|PKatkixJiCjp#--7z_bL9@k8T-owNWvGK?@O+<-j`1gs~L>r@D4hD4+^fV5m^&hj4f%S_)2s&oua)Ewx&}x?--tWB=x++Qk$n6FCP7YL)da-(CFun%=&-qF>MG*PHt<7w_(S17eu4NZH97CM`6siiS5`BKMtTuykhKZ0Mhq1i7z-E+WS&$To)ldBp0hzu9lFGbfm(3pW|&L$unkWdql^QVPYSOx$S?2^7!TqrXvBV43=}_bv?xo9Y!1To}fJv&4yFVP6r>%mQhE--anG>jIP;L>weX#OE!E)&XIv4abxjC>&EW36U@2J4no9NMjzp8m5eqBja)79kW<tuCdJxpwr|}a(p@rJ~X2!Dxmg^Ph}15@D`(_6RzfPIHOV$9ZrMN>%xPVL5F6Kk8g7#r4+NdqlI2pH7=e!Y3QFRGn!(7IV2}8QO;;7_bh5nFsRvNbe^9_sR+zy&g(F)wz=BnY7$<@(r4L>A|eWg?C`L(bd%%JaQMsoeVRrmqyLLXbZ!NmV*&a-m1EiO17aP+8lmCd`(dtFtRr}iC3N+&fu_N9BH41v*{iKxyX0}<YmGWh@rnh*B%RfQGgaVnTmU<KVTBVbh;rBAAj3*A+p*SDyE6ugO(pOMvBfdY9D6RdIWX?Y$^p4LLP8{gfW=TyDh(?ZjlposU<%B%YtOf43N9v_frH5I57n0;a)lafJF<}KM1p-F9aj%#XuRZ@T6Zz;u=V?Ztovj#A?bBFY%a@AE3jSqPK3hyNnwvLIzgM0voTur!`!-?d+`DnpPqSyeoR54fhlb^WL6r(Mh!wi1TInhYKLRkZpdK5HP|gFj5XzDf2SbQ4JMyW4O?aSym`EI6L)pxuxs>wpjJk&7XX!|mA1mq(UwHMw*CRHlK$FCn}O&xHgUA!^&U>ft`q^E)?w^n!RvMHk9jim{J=&qG9SN;#!d_-J&D(f>_z_dcRCORVa}N>X)Xt(CpF{IJ#0fZRlf20P#m<-PAgF)D91r;k6I!jf~QLtSker=|M=y@=Zl*U^y>Bdj|h?WN#m|h+P8G8k4nd1(oZ*6*RLaFla{V*9);waGyFz`<6e|VU7NydWD;n8-<%il`!IMPY_k3#?cO<kdvpD^@o9g@C-sBhE@0xF!FaYe`~LyF3BYrAFJ3H)4EM`t$Y~77>)C*829V!45ac2AFxzI`NVH2)!(^hc9>e248Vb6bu50(6p(J2QH6821dE3o?d*&XY#2;`Wv{>Vn{|#6h{K<q`nx19XYv|M{3td9LzYjKe^3%AdJGcRli?RfRvLsM&k_Bz%o}2gKC%To$m4R<HUS*b+wUl1aus7SIPQI(!qf1X+|DCe_GTRe1-?|#<>O74j?4Nlzf2kPaZa=b<|0{o#2uxL*iV(`rM)EHc4PiR"

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def main():
    target = ROOT / RELATIVE
    if not target.is_file():
        raise RuntimeError("V9 regression test not found. Upload installer to Blake-pyEfis root.")
    data = target.read_bytes()
    current = sha256(data)
    if current == EXPECTED_PATCHED:
        print("PASS: V9 test harness correction already installed; nothing changed")
        return
    if current != EXPECTED_ORIGINAL:
        raise RuntimeError("SAFETY STOP: V9 test differs from expected version; no files changed. SHA256=" + current)
    fixed = zlib.decompress(base64.b85decode(PAYLOAD))
    if sha256(fixed) != EXPECTED_PATCHED:
        raise RuntimeError("Internal correction checksum invalid")
    ast.parse(fixed.decode("utf8"), filename=RELATIVE)
    backup = target.with_name(target.name + ".before_qt_fixture_fix_" + time.strftime("%Y%m%d_%H%M%S") + ".bak")
    if backup.exists():
        raise RuntimeError("Backup already exists: " + str(backup))
    fd, temp = tempfile.mkstemp(prefix=".v9_test_", dir=target.parent)
    try:
        with os.fdopen(fd,"wb") as handle:
            handle.write(fixed)
        backup.write_bytes(data)
        os.replace(temp, target)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    assert sha256(target.read_bytes()) == EXPECTED_PATCHED
    print("BACKUP:",backup.relative_to(ROOT))
    print("PASS: Repaired Qt test initialization (qtbot) and HSI mock configuration")
    print("UNCHANGED: PFD source, terrain files, warnings, Docker image, launcher")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("V9 TEST FIX ERROR:", exc, file=sys.stderr)
        sys.exit(1)
