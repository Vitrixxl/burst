// compte <sortie> <commande…> : instructions et cycles (espace utilisateur), défauts de page, temps CPU et RAM de la commande et de ses enfants.
#define _GNU_SOURCE
#include <linux/perf_event.h>
#include <sys/syscall.h>
#include <sys/ioctl.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <unistd.h>
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#include <time.h>
static int ouvre(uint32_t t, uint64_t c) { struct perf_event_attr a; memset(&a, 0, sizeof a); a.size = sizeof a; a.type = t; a.config = c; a.disabled = 1; a.inherit = 1; a.enable_on_exec = 1; a.exclude_kernel = 1; a.exclude_hv = 1;
  a.read_format = PERF_FORMAT_TOTAL_TIME_ENABLED | PERF_FORMAT_TOTAL_TIME_RUNNING; return syscall(SYS_perf_event_open, &a, 0, -1, -1, PERF_FLAG_FD_CLOEXEC); }
static double lit(int f) { uint64_t v[3] = {0}; if (f < 0 || read(f, v, sizeof v) != sizeof v || !v[2]) return -1; return (double)v[0] * v[1] / v[2]; }
int main(int c, char **v) {
  // iTLB : les parcours de table finis, pour les pages énormes (Skylake : ITLB_MISSES.WALK_COMPLETED = 0x0e85)
  int f[4] = { ouvre(PERF_TYPE_HARDWARE, PERF_COUNT_HW_INSTRUCTIONS), ouvre(PERF_TYPE_HARDWARE, PERF_COUNT_HW_CPU_CYCLES), ouvre(PERF_TYPE_RAW, 0x0e85), ouvre(PERF_TYPE_HW_CACHE, PERF_COUNT_HW_CACHE_L1I | (PERF_COUNT_HW_CACHE_OP_READ << 8) | (PERF_COUNT_HW_CACHE_RESULT_MISS << 16)) };
  struct timespec a, b; clock_gettime(CLOCK_MONOTONIC, &a); pid_t p = fork();
  if (!p) { execvp(v[2], v + 2); _exit(127); }
  int st; struct rusage r; wait4(p, &st, 0, &r); clock_gettime(CLOCK_MONOTONIC, &b);
  FILE *o = fopen(v[1], "w"); fprintf(o, "{\"mur\":%.4f,\"cpu\":%.4f,\"sys\":%.4f,\"instr\":%.0f,\"cycles\":%.0f,\"itlb\":%.0f,\"l1i\":%.0f,\"rss\":%.1f,\"fautes\":%ld}\n", b.tv_sec - a.tv_sec + (b.tv_nsec - a.tv_nsec) / 1e9,
    r.ru_utime.tv_sec + r.ru_utime.tv_usec / 1e6 + r.ru_stime.tv_sec + r.ru_stime.tv_usec / 1e6, r.ru_stime.tv_sec + r.ru_stime.tv_usec / 1e6, lit(f[0]), lit(f[1]), lit(f[2]), lit(f[3]), r.ru_maxrss / 1024.0, r.ru_minflt);
  fclose(o); return WIFEXITED(st) ? WEXITSTATUS(st) : 128; }
