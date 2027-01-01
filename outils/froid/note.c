// note <rustc> <args…> : lance rustc et note dans $NOTE une ligne : crate, genre, instructions (Mi), mur, CPU, RAM, départ
#define _GNU_SOURCE
#include <linux/perf_event.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
static double t(void) { struct timespec x; clock_gettime(CLOCK_REALTIME, &x); return x.tv_sec + x.tv_nsec / 1e9; }
int main(int c, char **v) {
  const char *f = getenv("NOTE"), *nom = 0, *emit = "?", *type = "", *src = "?"; int essai = 0, inc = 0, opt = 0, clippy = strstr(v[1], "clippy") != 0;
  for (int i = 1; i < c; i++) {
    if (!strcmp(v[i], "--crate-name") && i + 1 < c) nom = v[i + 1];
    if (!strncmp(v[i], "--emit=", 7)) emit = strstr(v[i], "link") ? "build" : strstr(v[i], "metadata") ? "check" : v[i] + 7;
    if (!strcmp(v[i], "--crate-type") && i + 1 < c) type = v[i + 1];
    if (!strcmp(v[i], "--test")) essai = 1;
    if (!strncmp(v[i], "incremental=", 12)) inc = 1;
    if (!strncmp(v[i], "opt-level=", 10) && v[i][10] != '0') opt = 1;
    size_t n = strlen(v[i]); if (n > 3 && !strcmp(v[i] + n - 3, ".rs")) src = v[i];
  }
  if (getenv("NOTE_NOM")) { nom = strdup(getenv("NOTE_NOM")); unsetenv("NOTE_NOM"); emit = "lien"; inc = 1; }
  if (!f || !nom || !strcmp(nom, "___")) { execvp(v[1], v + 1); return 127; }
  char *prof = getenv("PROF");  // -Zself-profile dans ce dossier, pour les crates locales (source relative) optimisées
  int tout = getenv("PROF_TOUT") != 0; const char *ef = "";
  for (int i = 1; i < c; i++) if (!strncmp(v[i], "extra-filename=", 15)) ef = v[i] + 15;
  if (prof && strcmp(emit, "lien") && src[0] != '?' && (tout || (src[0] != '/' && opt))) { char **w = calloc(c + 3, sizeof *w); memcpy(w, v, c * sizeof *w); char *z; if (asprintf(&z, "-Zself-profile=%s", prof) < 0) return 1; w[c] = z; char *ev = getenv("PROF_EVENTS"), *pn = getenv("PROF_NOM"); char *y; if (asprintf(&y, "-Zself-profile-events=%s", ev && (!pn || !strcmp(pn, nom)) ? ev : "generic-activity,function-args") < 0) return 1; w[c + 1] = y; v = w; }
  if (strcmp(emit, "lien") && src[0] != '?' && (tout || (src[0] != '/' && opt))) setenv("RUSTC_BOOTSTRAP", "1", 1);  // avec ou sans profil : ne pas changer ce qui est compilé
  struct perf_event_attr a; memset(&a, 0, sizeof a); a.size = sizeof a; a.type = PERF_TYPE_HARDWARE; a.config = PERF_COUNT_HW_INSTRUCTIONS;
  a.inherit = 1; a.exclude_kernel = 1; a.exclude_hv = 1; a.disabled = 1; a.enable_on_exec = 1;
  int p2[2]; if (pipe(p2)) return 1; double d = t(); pid_t p = fork();
  if (!p) { char b; close(p2[1]); if (read(p2[0], &b, 1) < 0) _exit(1); close(p2[0]); execvp(v[1], v + 1); _exit(127); }
  int e[2] = {-1, -1}, ne = 0; const char *cp[2] = {"core", "atom"};
  for (int i = 0; i < 2; i++) { char w[80]; int ty; snprintf(w, sizeof w, "/sys/bus/event_source/devices/cpu_%s/type", cp[i]); FILE *g = fopen(w, "r"); if (g) { if (fscanf(g, "%d", &ty) == 1) { a.config = PERF_COUNT_HW_INSTRUCTIONS | (uint64_t)ty << 32; e[ne++] = syscall(SYS_perf_event_open, &a, p, -1, -1, PERF_FLAG_FD_CLOEXEC); } fclose(g); } }
  if (!ne) e[0] = syscall(SYS_perf_event_open, &a, p, -1, -1, PERF_FLAG_FD_CLOEXEC); close(p2[0]); if (write(p2[1], "x", 1) < 0) return 1; close(p2[1]);
  int s; waitpid(p, &s, 0); double q = t(); uint64_t n = 0, m; for (int i = 0; i < 2; i++) if (e[i] >= 0 && read(e[i], &m, 8) == 8) n += m; struct rusage u; getrusage(RUSAGE_CHILDREN, &u);
  char l[1024]; int k = snprintf(l, sizeof l, "%s\t%s%s%s%s\t%s\t%d\t%.0f\t%.3f\t%.3f\t%ld\t%.3f\t%s\t%d\t%s\n", nom, clippy ? "clippy" : emit, essai ? "+essai" : "", opt ? "+opt" : "", inc ? "" : "-inc", type, WIFEXITED(s) ? WEXITSTATUS(s) : -1, n / 1e6, q - d,
    u.ru_utime.tv_sec + u.ru_stime.tv_sec + (u.ru_utime.tv_usec + u.ru_stime.tv_usec) / 1e6, u.ru_maxrss / 1024, d, src, p, ef);
  int g = open(f, O_WRONLY | O_APPEND | O_CREAT, 0644); if (g >= 0 && write(g, l, k) < 0) {} return WIFEXITED(s) ? WEXITSTATUS(s) : 1; }
