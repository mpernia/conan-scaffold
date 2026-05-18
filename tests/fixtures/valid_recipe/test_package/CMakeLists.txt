cmake_minimum_required(VERSION 3.16)
project(test_package CXX)

find_package(nlohmann_json CONFIG REQUIRED)

add_executable(test_package test_package.cpp)
target_link_libraries(test_package nlohmann_json::nlohmann_json)
