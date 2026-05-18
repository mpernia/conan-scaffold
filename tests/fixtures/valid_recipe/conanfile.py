import os

from conan import ConanFile
from conan.tools.files import copy, get
from conan.tools.layout import basic_layout


class NlohmannJsonConan(ConanFile):
    name = "nlohmann_json"
    license = "MIT"
    homepage = "https://json.nlohmann.me"
    url = "https://github.com/nlohmann/json"
    description = "JSON for Modern C++"
    topics = ("json", "parser", "c++", "header-only", "modern-cpp")
    package_type = "header-library"
    settings = "os", "arch", "compiler", "build_type"

    def layout(self):
        basic_layout(self, src_folder="src")

    def source(self):
        get(self, **self.conan_data["sources"][self.version], strip_root=True)

    def build(self):
        pass

    def package(self):
        copy(self, "*.hpp", src=self.source_folder, dst=os.path.join(self.package_folder, "include"))

    def package_info(self):
        self.cpp_info.bindirs = []
        self.cpp_info.libdirs = []
