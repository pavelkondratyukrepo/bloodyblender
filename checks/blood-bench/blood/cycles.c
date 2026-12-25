#include <stdint.h>
#include <windows.h>
/* CPU cycles used by every thread of this process; unlike wall time it ignores time spent waiting for a core. */
uint64_t bench_cycles(void) { ULONG64 c = 0; QueryProcessCycleTime(GetCurrentProcess(), &c); return c; }
