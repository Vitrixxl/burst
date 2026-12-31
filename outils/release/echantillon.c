// echantillon <période> <programme> <args…> : adresse (dans le fichier) de chaque échantillon d'instructions, sur la sortie d'erreur
#define _GNU_SOURCE
#include <linux/perf_event.h>
#include <sys/syscall.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
int main(int c, char **v) {
    int go[2]; pipe(go); pid_t p = fork();
    if (!p) { char x; close(go[1]); read(go[0], &x, 1); execvp(v[2], v + 2); _exit(127); }
    struct perf_event_attr a = {.type = PERF_TYPE_HARDWARE, .size = sizeof a, .config = PERF_COUNT_HW_INSTRUCTIONS, .sample_period = atol(v[1]), .sample_type = PERF_SAMPLE_IP, .disabled = 1, .exclude_kernel = 1, .exclude_hv = 1, .enable_on_exec = 1, .mmap = 1, .wakeup_events = 64};
    { FILE *k = fopen("/sys/devices/cpu_core/type", "r"); int ty = 0; if (k) { fscanf(k, "%d", &ty); a.config |= (uint64_t)ty << 32; } } int cpu = -1, f = syscall(SYS_perf_event_open, &a, p, cpu, -1, 0); if (f < 0) { perror("perf"); return 1; }
    size_t n = 512, s = getpagesize(); struct perf_event_mmap_page *m = mmap(0, (n + 1) * s, PROT_READ | PROT_WRITE, MAP_SHARED, f, 0); if (m == MAP_FAILED) { perror("mmap"); return 1; }
    char *d = (char *)m + s, b[65536]; uint64_t base = 0, fin = 0, off = 0, t = 0; close(go[1]);
    for (int vivant = 1; vivant;) {
        struct pollfd q = {f, POLLIN, 0}; poll(&q, 1, 100); int st; vivant = waitpid(p, &st, WNOHANG) == 0; uint64_t h = __atomic_load_n(&m->data_head, __ATOMIC_ACQUIRE);
        while (t < h) {
            struct perf_event_header e; for (size_t i = 0; i < sizeof e; i++) ((char *)&e)[i] = d[(t + i) % (n * s)];
            for (size_t i = 0; i < e.size; i++) b[i] = d[(t + i) % (n * s)]; t += e.size;
            if (e.type == PERF_RECORD_MMAP) { struct { struct perf_event_header h; uint32_t pid, tid; uint64_t addr, len, pgoff; char nom[]; } *r = (void *)b; if (!base && strstr(r->nom, basename(v[2]))) { base = r->addr; fin = r->addr + r->len; off = r->pgoff; fprintf(stderr, "M %lx %lx\n", base, off); } }
            else if (e.type == PERF_RECORD_SAMPLE) { uint64_t ip = *(uint64_t *)(b + 8); fprintf(stderr, "%lx\n", ip >= base && ip < fin ? ip - base + off : 0UL); }
            else if (e.type == PERF_RECORD_LOST) fprintf(stderr, "PERDU\n");
        }
        __atomic_store_n(&m->data_tail, t, __ATOMIC_RELEASE);
    }
}
