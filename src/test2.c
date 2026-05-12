
int factorial(int n) {
    if (n <= 1) {
        return 1;
    } else {
        return n * factorial(n - 1);
    }
}

int main() {
    printf(factorial(3));
    printf(factorial(5));
    return 0;
}