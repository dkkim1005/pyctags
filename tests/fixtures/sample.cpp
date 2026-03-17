#include "sample_includes.h"
#include <vector>
#include <string>

#define MAX_SIZE 1024
#define SQUARE(x) ((x) * (x))

namespace mylib {

class MyClass {
public:
    MyClass(int val);
    void process();
    int getValue() const;

private:
    int m_value;
};

MyClass::MyClass(int val) : m_value(val) {}

void MyClass::process() {
    int squared = SQUARE(m_value);
    std::vector<int> data;
    data.push_back(squared);
}

int MyClass::getValue() const {
    return m_value;
}

struct Point {
    double x;
    double y;
};

enum Color {
    RED,
    GREEN,
    BLUE
};

typedef unsigned long ulong;

using PointAlias = Point;
using IntAlias = int;
using ULongAlias = unsigned long;

template<typename T>
class Container {
public:
    void add(T item);
    T get(int index) const;
};

template<typename T>
T compute(T a, T b) {
    return a + b;
}

void freeFunction(int arg) {
    MyClass obj(arg);
    obj.process();
    int val = obj.getValue();
    int result = compute(val, arg);
}

}  // namespace mylib

int main() {
    mylib::MyClass obj(42);
    obj.process();
    mylib::freeFunction(10);
    return 0;
}
