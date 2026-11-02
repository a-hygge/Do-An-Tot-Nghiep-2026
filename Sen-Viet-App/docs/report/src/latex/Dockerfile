FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    texlive-xetex \
    texlive-latex-recommended \
    texlive-latex-extra \
    texlive-fonts-recommended \
    texlive-plain-generic \
    tex-gyre \
    lmodern \
    fonts-lmodern \
    fontconfig \
    latexmk \
    && fc-cache -fv \
    && rm -rf /var/lib/apt/lists/*

RUN apt-get update && apt-get install -y --no-install-recommends \
    fonts-texgyre \
    && fc-cache -fv \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /work/latex
