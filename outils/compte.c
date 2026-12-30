// compte <commande...> : instructions (mode utilisateur) de la commande et de tous ses enfants, temps, CPU
#define _GNU_SOURCE
#include <linux/perf_event.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
int main(int c, char **v) {
  struct perf_event_attr a; memset(&a, 0, sizeof a); a.size = sizeof a; a.type = PERF_TYPE_HARDWARE; a.config = PERF_COUNT_HW_INSTRUCTIONS;
  a.inherit = 1; a.exclude_kernel = 1; a.exclude_hv = 1; a.disabled = 1; a.enable_on_exec = 1;
  // Un processeur à deux sortes de cœurs a deux compteurs : il faut les additionner
  int types[2] = {0, 0}, nt = 0; const char *noms[2] = {"core", "atom"};
  for (int i = 0; i < 2; i++) { char q[80]; snprintf(q, sizeof q, "/sys/bus/event_source/devices/cpu_%s/type", noms[i]); FILE *g = fopen(q, "r"); if (g) { if (fscanf(g, "%d", &types[nt]) == 1) nt++; fclose(g); } }
  if (nt < 2) { nt = 1; types[0] = 0; }
  int t[2]; if (pipe(t)) return 1;
  struct timespec x, y; clock_gettime(CLOCK_MONOTONIC, &x);
  pid_t p = fork(); if (!p) { char b; close(t[1]); if (read(t[0], &b, 1) < 0) _exit(1); close(t[0]); execvp(v[1], v + 1); _exit(127); }
  int f[2]; for (int i = 0; i < nt; i++) { a.config = PERF_COUNT_HW_INSTRUCTIONS | (uint64_t)types[i] << 32; f[i] = syscall(SYS_perf_event_open, &a, p, -1, -1, 0); if (f[i] < 0) perror("perf_event_open"); } close(t[0]); if (write(t[1], "x", 1) < 0) return 1; close(t[1]);
  int s; waitpid(p, &s, 0); clock_gettime(CLOCK_MONOTONIC, &y); uint64_t n = 0, m; for (int i = 0; i < nt; i++) if (f[i] >= 0 && read(f[i], &m, 8) == 8) n += m;
  struct rusage u; getrusage(RUSAGE_CHILDREN, &u);
  fprintf(stderr, "COMPTE %.3f Gi  mur %.2f s  cpu %.2f s\n", n / 1e9, y.tv_sec - x.tv_sec + (y.tv_nsec - x.tv_nsec) / 1e9, u.ru_utime.tv_sec + u.ru_stime.tv_sec + (u.ru_utime.tv_usec + u.ru_stime.tv_usec) / 1e6);
  return WIFEXITED(s) ? WEXITSTATUS(s) : 1; }
