class Engine {
public:
    void run() {}
};

struct Config {
    int value;
};

Engine* createEngine() { return nullptr; }
Config getConfig() { return Config{}; }

void example() {
    auto engine = createEngine();
    auto cfg = getConfig();
    auto& ref = engine;
    auto* ptr = &engine;
    Engine direct;
    auto tmpl = std::make_unique<Engine>();
    int x = 42;
}
