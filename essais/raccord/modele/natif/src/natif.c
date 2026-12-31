int natif_double(int x) { return x * 2; }
int natif_rappel(int (*f)(int), int x) { return f(x) + 1; }
