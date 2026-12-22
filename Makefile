# Цілі для Linux (KDE Plasma). У Windows замість make — install.ps1.
.PHONY: help install dictation settings uninstall check dist

help:  ## показати цілі
	@sed -n 's/^\([a-z]*\):.*## /make \1\t— /p' Makefile

install: check  ## встановити або оновити
	./install.sh

dictation: check  ## встановити разом із диктуванням (≈3,5 ГБ)
	./install.sh --dictation

settings:  ## відкрити вікно налаштувань
	python3 settings.py

uninstall:  ## прибрати (правила лишаються)
	./install.sh --remove

check:  ## перевірити синтаксис
	@bash -n install.sh
	@python3 -c 'import ast, glob; [ast.parse(open(f, encoding="utf-8").read(), f) for f in glob.glob("*.py")]'

dist: check  ## архів для релізу в dist/
	@mkdir -p dist
	tar czf dist/vibechatting.tar.gz --transform 's,^,vibechatting/,' *.py install.sh install.ps1 tests packaging Makefile rules.md presets.json README.md LICENSE
