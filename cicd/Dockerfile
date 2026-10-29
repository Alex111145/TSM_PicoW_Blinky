# Fetch ubuntu image
FROM ubuntu:24.04

# Install prerequisites
RUN \
    apt update \
    && apt install -y git python3 ca-certificates \
    && apt install -y cmake gcc-arm-none-eabi gdb-arm-none-eabi libnewlib-arm-none-eabi build-essential ninja-build

# Install doxygen and graphviz
RUN apt-get install -y doxygen graphviz

# Install Pico SDK
RUN \
    mkdir -p /project/src/ \
    && cd /project \
    && git clone https://github.com/raspberrypi/pico-sdk.git --branch master \
    && cd pico-sdk/ \
    && git checkout tags/2.1.1 \
    && git submodule update --init

# Set the Pico SDK environment variable
ENV PICO_SDK_PATH=/project/pico-sdk/

# Copy project sources into image
# (build context is the repo root, see .gitlab-ci.yml)
COPY firmware/CMakePresets.json  /project/
COPY firmware/CMakeLists.txt     /project/
COPY firmware/gcovr              /project/gcovr/
COPY firmware/doxy               /project/doxy/
COPY firmware/McuLib             /project/McuLib/
COPY firmware/src                /project/src/
COPY firmware/README.md         /project/README.md

# Build project
RUN \
    cd /project \
    && cmake --preset Release \
    && cmake --build --preset app-release

# Create documentation
RUN \
    cd /project/doxy \
    && doxygen Doxyfile

# Command that will be invoked when the container starts
ENTRYPOINT ["/bin/bash"]
