#!/usr/bin/env python3
"""
NeuroLinux Performance Benchmark Tool

This script runs performance benchmarks on critical paths in the NeuroLinux system.
"""

import argparse
import asyncio
import json
import os
import sys
import time
import statistics
from datetime import datetime
from typing import Dict, List, Any, Optional

try:
    import zmq
    import zmq.asyncio
    ZMQ_AVAILABLE = True
except ImportError:
    ZMQ_AVAILABLE = False
    print("⚠️  ZeroMQ not available. Install: pip install pyzmq")

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False
    print("⚠️  psutil not available. Install: pip install psutil")

try:
    import aiohttp
    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False
    print("⚠️  aiohttp not available. Install: pip install aiohttp")

try:
    import matplotlib.pyplot as plt
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False
    print("⚠️  matplotlib not available. Install: pip install matplotlib")

# Configure logging
import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("benchmark")


class BenchmarkResult:
    """Stores results of a benchmark run"""
    
    def __init__(self, name: str, description: str):
        self.name = name
        self.description = description
        self.start_time = datetime.now()
        self.end_time: Optional[datetime] = None
        self.iterations = 0
        self.successful = 0
        self.failed = 0
        self.latencies: List[float] = []
        self.throughputs: List[float] = []
        self.errors: List[str] = []
        self.metadata: Dict[str, Any] = {}
    
    def add_latency(self, latency_ms: float):
        """Add a latency measurement"""
        self.latencies.append(latency_ms)
    
    def add_throughput(self, throughput: float):
        """Add a throughput measurement (ops/sec)"""
        self.throughputs.append(throughput)
    
    def add_error(self, error: str):
        """Add an error message"""
        self.errors.append(error)
    
    def complete(self):
        """Mark the benchmark as complete"""
        self.end_time = datetime.now()
    
    def summary(self) -> Dict[str, Any]:
        """Get a summary of the benchmark results"""
        duration = (self.end_time - self.start_time).total_seconds() if self.end_time else 0
        
        latency_stats = {
            "min": min(self.latencies) if self.latencies else 0,
            "max": max(self.latencies) if self.latencies else 0,
            "avg": statistics.mean(self.latencies) if self.latencies else 0,
            "median": statistics.median(self.latencies) if self.latencies else 0,
            "p95": statistics.quantiles(self.latencies, n=20)[18] if len(self.latencies) >= 20 else 0,
            "p99": statistics.quantiles(self.latencies, n=100)[98] if len(self.latencies) >= 100 else 0,
        }
        
        throughput_stats = {
            "min": min(self.throughputs) if self.throughputs else 0,
            "max": max(self.throughputs) if self.throughputs else 0,
            "avg": statistics.mean(self.throughputs) if self.throughputs else 0,
        }
        
        return {
            "name": self.name,
            "description": self.description,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": duration,
            "iterations": self.iterations,
            "successful": self.successful,
            "failed": self.failed,
            "success_rate": (self.successful / self.iterations * 100) if self.iterations > 0 else 0,
            "latency_ms": latency_stats,
            "throughput_ops_sec": throughput_stats,
            "error_count": len(self.errors),
            "metadata": self.metadata,
        }
    
    def plot(self, output_dir: str):
        """Generate plots for the benchmark results"""
        if not MATPLOTLIB_AVAILABLE:
            logger.warning("matplotlib not available, skipping plot generation")
            return
        
        os.makedirs(output_dir, exist_ok=True)
        
        # Latency plot
        if self.latencies:
            plt.figure(figsize=(10, 6))
            plt.hist(self.latencies, bins=50, alpha=0.7)
            plt.xlabel('Latency (ms)')
            plt.ylabel('Frequency')
            plt.title(f'Latency Distribution: {self.name}')
            plt.grid(True, alpha=0.3)
            plt.savefig(f"{output_dir}/{self.name}_latency.png")
            plt.close()
        
        # Throughput plot
        if self.throughputs:
            plt.figure(figsize=(10, 6))
            plt.plot(range(len(self.throughputs)), self.throughputs)
            plt.xlabel('Measurement')
            plt.ylabel('Throughput (ops/sec)')
            plt.title(f'Throughput: {self.name}')
            plt.grid(True, alpha=0.3)
            plt.savefig(f"{output_dir}/{self.name}_throughput.png")
            plt.close()


class ZeroMQBenchmark:
    """Benchmarks ZeroMQ performance"""
    
    def __init__(self, iterations: int = 10000, message_size: int = 1024):
        self.iterations = iterations
        self.message_size = message_size
        self.context = zmq.asyncio.Context()
    
    async def run_pub_sub_benchmark(self) -> BenchmarkResult:
        """Benchmark pub/sub messaging"""
        result = BenchmarkResult(
            name="zeromq_pub_sub",
            description=f"ZeroMQ PUB/SUB with {self.message_size} byte messages"
        )
        result.metadata["message_size"] = self.message_size
        result.iterations = self.iterations
        
        # Create sockets
        pub_socket = self.context.socket(zmq.PUB)
        pub_socket.bind("tcp://127.0.0.1:5555")
        
        sub_socket = self.context.socket(zmq.SUB)
        sub_socket.connect("tcp://127.0.0.1:5555")
        sub_socket.setsockopt_string(zmq.SUBSCRIBE, "topic")
        
        # Wait for connection to establish
        await asyncio.sleep(0.5)
        
        # Create test message
        message = b"X" * self.message_size
        
        # Run benchmark
        start_time = time.time()
        
        for i in range(self.iterations):
            try:
                send_time = time.time()
                await pub_socket.send_multipart([b"topic", message])
                
                topic, received = await asyncio.wait_for(sub_socket.recv_multipart(), timeout=1.0)
                recv_time = time.time()
                
                latency_ms = (recv_time - send_time) * 1000
                result.add_latency(latency_ms)
                result.successful += 1
                
            except Exception as e:
                result.add_error(f"Iteration {i}: {str(e)}")
                result.failed += 1
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # Calculate throughput
        throughput = self.iterations / total_time
        result.add_throughput(throughput)
        
        # Clean up
        pub_socket.close()
        sub_socket.close()
        
        result.complete()
        return result
    
    async def run_req_rep_benchmark(self) -> BenchmarkResult:
        """Benchmark request/reply messaging"""
        result = BenchmarkResult(
            name="zeromq_req_rep",
            description=f"ZeroMQ REQ/REP with {self.message_size} byte messages"
        )
        result.metadata["message_size"] = self.message_size
        result.iterations = self.iterations
        
        # Create server task
        async def server_task():
            socket = self.context.socket(zmq.REP)
            socket.bind("tcp://127.0.0.1:5556")
            
            try:
                for _ in range(self.iterations):
                    message = await socket.recv()
                    await socket.send(message)
            finally:
                socket.close()
        
        # Start server
        server = asyncio.create_task(server_task())
        
        # Wait for server to start
        await asyncio.sleep(0.5)
        
        # Create client socket
        client = self.context.socket(zmq.REQ)
        client.connect("tcp://127.0.0.1:5556")
        
        # Create test message
        message = b"X" * self.message_size
        
        # Run benchmark
        start_time = time.time()
        
        for i in range(self.iterations):
            try:
                send_time = time.time()
                await client.send(message)
                
                response = await asyncio.wait_for(client.recv(), timeout=1.0)
                recv_time = time.time()
                
                latency_ms = (recv_time - send_time) * 1000
                result.add_latency(latency_ms)
                result.successful += 1
                
            except Exception as e:
                result.add_error(f"Iteration {i}: {str(e)}")
                result.failed += 1
        
        end_time = time.time()
        total_time = end_time - start_time
        
        # Calculate throughput
        throughput = self.iterations / total_time
        result.add_throughput(throughput)
        
        # Clean up
        client.close()
        server.cancel()
        try:
            await server
        except asyncio.CancelledError:
            pass
        
        result.complete()
        return result


class APIPerfBenchmark:
    """Benchmarks API performance"""
    
    def __init__(self, base_url: str, iterations: int = 100):
        self.base_url = base_url
        self.iterations = iterations
    
    async def run_api_benchmark(self) -> BenchmarkResult:
        """Benchmark API endpoints"""
        if not AIOHTTP_AVAILABLE:
            raise RuntimeError("aiohttp not available")
        
        result = BenchmarkResult(
            name="api_performance",
            description=f"API endpoint performance for {self.base_url}"
        )
        result.metadata["base_url"] = self.base_url
        result.iterations = self.iterations
        
        # List of endpoints to test
        endpoints = [
            "/health",
            "/api/devices",
            "/api/models",
        ]
        
        async with aiohttp.ClientSession() as session:
            for endpoint in endpoints:
                url = f"{self.base_url}{endpoint}"
                endpoint_result = BenchmarkResult(
                    name=f"api_{endpoint.replace('/', '_')}",
                    description=f"Performance for {url}"
                )
                endpoint_result.iterations = self.iterations
                
                # Run benchmark for this endpoint
                start_time = time.time()
                
                for i in range(self.iterations):
                    try:
                        req_start = time.time()
                        async with session.get(url) as response:
                            await response.text()
                        req_end = time.time()
                        
                        latency_ms = (req_end - req_start) * 1000
                        endpoint_result.add_latency(latency_ms)
                        endpoint_result.successful += 1
                        
                    except Exception as e:
                        endpoint_result.add_error(f"Iteration {i}: {str(e)}")
                        endpoint_result.failed += 1
                
                end_time = time.time()
                total_time = end_time - start_time
                
                # Calculate throughput
                throughput = self.iterations / total_time
                endpoint_result.add_throughput(throughput)
                endpoint_result.complete()
                
                # Add endpoint result to main result metadata
                result.metadata[endpoint] = endpoint_result.summary()
        
        result.complete()
        return result


class SystemBenchmark:
    """Benchmarks system performance"""
    
    def __init__(self, duration_seconds: int = 10):
        self.duration_seconds = duration_seconds
    
    async def run_system_benchmark(self) -> BenchmarkResult:
        """Benchmark system resource usage"""
        if not PSUTIL_AVAILABLE:
            raise RuntimeError("psutil not available")
        
        result = BenchmarkResult(
            name="system_resources",
            description=f"System resource usage over {self.duration_seconds} seconds"
        )
        
        # Collect CPU and memory usage over time
        start_time = time.time()
        end_time = start_time + self.duration_seconds
        
        cpu_percentages = []
        memory_percentages = []
        disk_io_rates = []
        network_io_rates = []
        
        # Get initial IO counters
        last_disk_io = psutil.disk_io_counters()
        last_net_io = psutil.net_io_counters()
        last_time = time.time()
        
        while time.time() < end_time:
            # CPU and memory
            cpu_percent = psutil.cpu_percent(interval=0.1)
            memory = psutil.virtual_memory()
            
            # Disk IO
            current_disk_io = psutil.disk_io_counters()
            current_time = time.time()
            time_diff = current_time - last_time
            
            read_bytes_sec = (current_disk_io.read_bytes - last_disk_io.read_bytes) / time_diff
            write_bytes_sec = (current_disk_io.write_bytes - last_disk_io.write_bytes) / time_diff
            
            # Network IO
            current_net_io = psutil.net_io_counters()
            sent_bytes_sec = (current_net_io.bytes_sent - last_net_io.bytes_sent) / time_diff
            recv_bytes_sec = (current_net_io.bytes_recv - last_net_io.bytes_recv) / time_diff
            
            # Store measurements
            cpu_percentages.append(cpu_percent)
            memory_percentages.append(memory.percent)
            disk_io_rates.append((read_bytes_sec, write_bytes_sec))
            network_io_rates.append((sent_bytes_sec, recv_bytes_sec))
            
            # Update last values
            last_disk_io = current_disk_io
            last_net_io = current_net_io
            last_time = current_time
            
            # Sleep a bit
            await asyncio.sleep(0.5)
        
        # Store results
        result.metadata["cpu"] = {
            "min": min(cpu_percentages),
            "max": max(cpu_percentages),
            "avg": statistics.mean(cpu_percentages),
        }
        
        result.metadata["memory"] = {
            "min": min(memory_percentages),
            "max": max(memory_percentages),
            "avg": statistics.mean(memory_percentages),
        }
        
        result.metadata["disk_io"] = {
            "read_bytes_sec": {
                "min": min(r for r, _ in disk_io_rates),
                "max": max(r for r, _ in disk_io_rates),
                "avg": statistics.mean(r for r, _ in disk_io_rates),
            },
            "write_bytes_sec": {
                "min": min(w for _, w in disk_io_rates),
                "max": max(w for _, w in disk_io_rates),
                "avg": statistics.mean(w for _, w in disk_io_rates),
            },
        }
        
        result.metadata["network_io"] = {
            "sent_bytes_sec": {
                "min": min(s for s, _ in network_io_rates),
                "max": max(s for s, _ in network_io_rates),
                "avg": statistics.mean(s for s, _ in network_io_rates),
            },
            "recv_bytes_sec": {
                "min": min(r for _, r in network_io_rates),
                "max": max(r for _, r in network_io_rates),
                "avg": statistics.mean(r for _, r in network_io_rates),
            },
        }
        
        result.complete()
        return result


async def run_all_benchmarks(args):
    """Run all benchmarks"""
    results = []
    
    # Create output directory
    os.makedirs(args.output_dir, exist_ok=True)
    
    # Run ZeroMQ benchmarks if available
    if ZMQ_AVAILABLE and args.zeromq:
        logger.info("Running ZeroMQ benchmarks...")
        zmq_bench = ZeroMQBenchmark(
            iterations=args.iterations,
            message_size=args.message_size
        )
        
        # PUB/SUB benchmark
        logger.info("Running PUB/SUB benchmark...")
        pub_sub_result = await zmq_bench.run_pub_sub_benchmark()
        results.append(pub_sub_result)
        pub_sub_result.plot(args.output_dir)
        
        # REQ/REP benchmark
        logger.info("Running REQ/REP benchmark...")
        req_rep_result = await zmq_bench.run_req_rep_benchmark()
        results.append(req_rep_result)
        req_rep_result.plot(args.output_dir)
    
    # Run API benchmarks if available
    if AIOHTTP_AVAILABLE and args.api:
        logger.info("Running API benchmarks...")
        api_bench = APIPerfBenchmark(
            base_url=args.api_url,
            iterations=args.api_iterations
        )
        
        try:
            api_result = await api_bench.run_api_benchmark()
            results.append(api_result)
        except Exception as e:
            logger.error(f"API benchmark failed: {e}")
    
    # Run system benchmarks
    if PSUTIL_AVAILABLE and args.system:
        logger.info("Running system benchmarks...")
        sys_bench = SystemBenchmark(
            duration_seconds=args.system_duration
        )
        
        try:
            sys_result = await sys_bench.run_system_benchmark()
            results.append(sys_result)
        except Exception as e:
            logger.error(f"System benchmark failed: {e}")
    
    # Save results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results_file = f"{args.output_dir}/benchmark_results_{timestamp}.json"
    
    with open(results_file, 'w') as f:
        json.dump({
            "timestamp": timestamp,
            "results": [r.summary() for r in results]
        }, f, indent=2)
    
    logger.info(f"Benchmark results saved to {results_file}")
    
    # Print summary
    print("\n=== Benchmark Summary ===")
    for result in results:
        summary = result.summary()
        print(f"\n{summary['name']}: {summary['description']}")
        print(f"  Iterations: {summary['iterations']}")
        print(f"  Success rate: {summary['success_rate']:.2f}%")
        
        if summary['latency_ms']['avg'] > 0:
            print(f"  Latency (ms):")
            print(f"    Avg: {summary['latency_ms']['avg']:.2f}")
            print(f"    Min: {summary['latency_ms']['min']:.2f}")
            print(f"    Max: {summary['latency_ms']['max']:.2f}")
            print(f"    P95: {summary['latency_ms']['p95']:.2f}")
        
        if summary['throughput_ops_sec']['avg'] > 0:
            print(f"  Throughput (ops/sec):")
            print(f"    Avg: {summary['throughput_ops_sec']['avg']:.2f}")
            print(f"    Min: {summary['throughput_ops_sec']['min']:.2f}")
            print(f"    Max: {summary['throughput_ops_sec']['max']:.2f}")


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="NeuroLinux Performance Benchmark Tool")
    
    # General options
    parser.add_argument("--output-dir", default="benchmark_results",
                        help="Directory to save benchmark results")
    
    # ZeroMQ benchmark options
    parser.add_argument("--zeromq", action="store_true",
                        help="Run ZeroMQ benchmarks")
    parser.add_argument("--iterations", type=int, default=10000,
                        help="Number of iterations for ZeroMQ benchmarks")
    parser.add_argument("--message-size", type=int, default=1024,
                        help="Message size in bytes for ZeroMQ benchmarks")
    
    # API benchmark options
    parser.add_argument("--api", action="store_true",
                        help="Run API benchmarks")
    parser.add_argument("--api-url", default="http://localhost:8000",
                        help="Base URL for API benchmarks")
    parser.add_argument("--api-iterations", type=int, default=100,
                        help="Number of iterations for API benchmarks")
    
    # System benchmark options
    parser.add_argument("--system", action="store_true",
                        help="Run system benchmarks")
    parser.add_argument("--system-duration", type=int, default=10,
                        help="Duration in seconds for system benchmarks")
    
    # Parse arguments
    args = parser.parse_args()
    
    # Run all benchmarks
    asyncio.run(run_all_benchmarks(args))


if __name__ == "__main__":
    main()
