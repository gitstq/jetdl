.PHONY: test build install clean help

PYTHON ?= python3
BUILD := $(PYTHON) -m build

help:
	@echo "jetdl 开发命令："
	@echo "  make test    运行全量单元测试"
	@echo "  make build   构建 sdist + wheel 分发包"
	@echo "  make install 以可编辑模式安装"
	@echo "  make clean   清理构建产物"

test:
	$(PYTHON) -m unittest discover -s tests -v

build:
	$(BUILD)

install:
	$(PYTHON) -m pip install -e .

clean:
	rm -rf build dist *.egg-info jetdl.egg-info
	find . -type d -name __pycache__ -exec rm -rf {} +
