// chaque <commande…> : note dans $CHAQUE, pour chaque rustc : crate, instructions, CPU, RAM de pointe. À mettre en RUSTC_WRAPPER.
#define _GNU_SOURCE
#include <fcntl.h>
#include <linux/perf_event.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>
int main(int c, char **v) {
  const char *n = 0, *t = "?"; int meta = 0;
  for (int i = 1; i + 1 < c; i++) { if (!strcmp(v[i], "--crate-name")) n = v[i + 1]; if (!strcmp(v[i], "--crate-type")) t = v[i + 1]; if (!strcmp(v[i], "--cap-lints")) meta = 1; }
  char *f = getenv("CHAQUE"); if (!n || !f || !strcmp(n, "___")) { execvp(v[1], v + 1); _exit(127); }
  struct perf_event_attr a; memset(&a, 0, sizeof a); a.size = sizeof a; a.type = PERF_TYPE_HARDWARE; a.config = PERF_COUNT_HW_INSTRUCTIONS; a.inherit = 1; a.exclude_kernel = 1; a.exclude_hv = 1; a.disabled = 1; a.enable_on_exec = 1;
  int k[2]; if (pipe2(k, O_CLOEXEC)) return 1;
  pid_t p = fork(); if (!p) { char b; close(k[1]); if (read(k[0], &b, 1) < 0) _exit(1); execvp(v[1], v + 1); _exit(127); }
  int e = syscall(SYS_perf_event_open, &a, p, -1, -1, PERF_FLAG_FD_CLOEXEC); if (write(k[1], "x", 1) < 0) return 1; close(k[1]);
  int s; struct rusage u; wait4(p, &s, 0, &u); uint64_t m = 0; if (e >= 0 && read(e, &m, 8) != 8) m = 0;
  char l[400]; int z = snprintf(l, sizeof l, "%s\t%s\t%s\t%.4f\t%.3f\t%ld\n", n, t, meta ? "reg" : "local", m / 1e9, u.ru_utime.tv_sec + u.ru_stime.tv_sec + (u.ru_utime.tv_usec + u.ru_stime.tv_usec) / 1e6, u.ru_maxrss / 1024);
  int d = open(f, O_WRONLY | O_CREAT | O_APPEND, 0644); if (d >= 0) { if (write(d, l, z) < 0) {} close(d); }
  return WIFEXITED(s) ? WEXITSTATUS(s) : 128 + WTERMSIG(s); }
