wxread: wxread.swift
	swiftc -O wxread.swift -o wxread

.PHONY: test
test:
	python3 -m unittest -v
