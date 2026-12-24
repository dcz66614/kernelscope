import kernelscope


def test_package_imports():
    assert kernelscope.__version__ == "1.0.0"
    assert kernelscope.ALGORITHM_VERSION.startswith("kernelscope-algo/")
