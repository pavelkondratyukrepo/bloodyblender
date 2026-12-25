# Source from Git Bash: puts the Windows Blood toolchain on PATH and enters the repo root.
# VS 2022 Build Tools on C: is required; Blood 0.0.22 rejects headers from the VS 2026 install on D:.
T="${BLOOD_TOOLCHAIN:-D:/GameDevTools/blood-toolchain}"
export PATH="$(cygpath -u "$T")/blood/bin:$(cygpath -u "$T")/llvm/bin:$PATH"
export BLOOD_CC="$(cygpath -w "$T/llvm/bin/clang.exe")"
export VSINSTALLDIR='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\'
export VCINSTALLDIR="${VSINSTALLDIR}VC\\" VCToolsVersion=14.44.35207
export VCToolsInstallDir="${VCINSTALLDIR}Tools\\MSVC\\${VCToolsVersion}\\"
export WindowsSdkDir='C:\Program Files (x86)\Windows Kits\10\' UCRTVersion=10.0.26100.0
export UniversalCRTSdkDir="$WindowsSdkDir" WindowsSDKVersion="${UCRTVersion}\\"
export INCLUDE="${VCToolsInstallDir}include;${WindowsSdkDir}include\\${UCRTVersion}\\ucrt;${WindowsSdkDir}include\\${UCRTVersion}\\um;${WindowsSdkDir}include\\${UCRTVersion}\\shared"
export LIB="${VCToolsInstallDir}lib\\x64;${WindowsSdkDir}lib\\${UCRTVersion}\\ucrt\\x64;${WindowsSdkDir}lib\\${UCRTVersion}\\um\\x64"
cd "$(dirname "${BASH_SOURCE[0]}")/.."
