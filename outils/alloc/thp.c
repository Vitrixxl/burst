#define _GNU_SOURCE
#include <link.h>
#include <string.h>
#include <sys/mman.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
static int mode, dit;
static int f(struct dl_phdr_info *i, size_t s, void *d) {
  if (!strstr(i->dlpi_name, "librustc_driver") && !strstr(i->dlpi_name, "libLLVM")) return 0;
  for (int k = 0; k < i->dlpi_phnum; k++) { const ElfW(Phdr) *p = &i->dlpi_phdr[k];
    if (p->p_type != PT_LOAD || !(p->p_flags & PF_X)) continue;
    size_t H = 2 << 20, a = i->dlpi_addr + p->p_vaddr, b = a + p->p_memsz; a = (a + H - 1) & ~(H - 1); b &= ~(H - 1);
    if (a >= b) { if (dit) fprintf(stderr, "%s: segment trop petit %zx\n", i->dlpi_name, (size_t)p->p_memsz); continue; }
    struct timespec t, u; clock_gettime(CLOCK_MONOTONIC, &t); int r = madvise((void *)a, b - a, mode); int e = errno; clock_gettime(CLOCK_MONOTONIC, &u);
    if (dit) fprintf(stderr, "%s: vaddr %lx +%zu Mo madvise(%d) = %d %s, %.0f us, base alignée %d\n", strrchr(i->dlpi_name, '/'), (long)p->p_vaddr, (b - a) >> 20, mode, r, r ? strerror(e) : "", (u.tv_sec - t.tv_sec) * 1e6 + (u.tv_nsec - t.tv_nsec) / 1e3, (int)(i->dlpi_addr % H == 0)); }
  return 0; }
__attribute__((constructor)) static void g(void) { char *m = getenv("THP_CODE"); if (!m) return; mode = atoi(m); dit = !!getenv("THP_DIT"); dl_iterate_phdr(f, 0);
  if (dit) { char l[256]; FILE *s = fopen("/proc/self/smaps_rollup", "r"); while (fgets(l, 256, s)) if (strstr(l, "FilePmd") || strstr(l, "AnonHuge") || strstr(l, "Rss:")) fputs(l, stderr); fclose(s); } }
