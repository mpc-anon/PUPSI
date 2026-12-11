"""Mechanical API adaptation to libOTe d0e4992; no protocol/default changes."""
import sys
from pathlib import Path

root = Path(sys.argv[1])
p = root/'volePSI/RsOprf.h'
s = p.read_text()
assert s.count('.mMultType =') == 2
p.write_text(s.replace('.mMultType =', '.mLpnMultType ='))
p = root/'volePSI/RsOprf.cpp'
s = p.read_text()
assert s.count('.mMalType =') == 2
s = s.replace('.mMalType =', '.mSecurityType =')
s = s.replace('mVoleSender.configure(mPaxos.size(), oc::SilentBaseType::Base);',
              'mVoleSender.configure(mPaxos.size(), mVoleSender.mSecurityType, mVoleSender.mLpnMultType, oc::SilentBaseType::Base);')
s = s.replace('mVoleRecver.configure(n, oc::SilentBaseType::Base);',
              'mVoleRecver.configure(n, mVoleRecver.mSecurityType, mVoleRecver.mLpnMultType, oc::SilentBaseType::Base);')
p.write_text(s)
