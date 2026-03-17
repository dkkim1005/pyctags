#include "sample_includes.h"
#include <cuda_runtime.h>

#define BLOCK_SIZE 256

__device__ float deviceHelper(float x) {
    return x * x;
}

__global__ void vectorAdd(const float* a, const float* b, float* c, int n) {
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    if (idx < n) {
        c[idx] = a[idx] + b[idx];
    }
}

__global__ void vectorSquare(float* data, int n) {
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    if (idx < n) {
        data[idx] = deviceHelper(data[idx]);
    }
}

__host__ void launchKernels(float* a, float* b, float* c, int n) {
    int blocks = (n + BLOCK_SIZE - 1) / BLOCK_SIZE;
    vectorAdd<<<blocks, BLOCK_SIZE>>>(a, b, c, n);
    vectorSquare<<<blocks, BLOCK_SIZE>>>(c, n);
    cudaDeviceSynchronize();
}

int main() {
    launchKernels(nullptr, nullptr, nullptr, 1024);
    return 0;
}
