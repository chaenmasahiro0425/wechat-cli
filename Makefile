.PHONY: all test
all: wxread wxcompose

wxread: wxread.swift
	swiftc -O wxread.swift -o wxread

wxcompose: messaging/Delivery.swift messaging/WeChat.swift messaging/Review.swift messaging/main.swift
	swiftc -O $^ -o $@

test:
	python3 -m unittest -v
