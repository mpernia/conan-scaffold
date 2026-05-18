from conan import ConanFile


class InvalidPackageConan(ConanFile):
    name = "invalid_package"
    description = "A recipe missing required fields and methods"
    topics = ("test",)
