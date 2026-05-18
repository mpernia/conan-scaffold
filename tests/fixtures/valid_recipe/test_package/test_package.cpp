#include <nlohmann/json.hpp>
#include <iostream>

int main() {
    auto json = nlohmann::json::parse(R"({"hello": "world"})");
    std::cout << json["hello"] << std::endl;
    return 0;
}
