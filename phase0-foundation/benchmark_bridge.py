#!/usr/bin/env python3
"""
Performance benchmarking for NeuroLinux NIS Bridge
"""

import asyncio
import time
import psutil
import sys
from nis_bridge_enhanced import EnhancedNISBridge


async def benchmark_service_startup():
    """Benchmark service startup time"""
    print("\n📊 Benchmarking Service Startup")
    print("=" * 70)
    
    bridge = EnhancedNISBridge(use_zeromq=False)
    await bridge.initialize()
    
    services = ["vision", "memory", "reasoning", "emotion", "action"]
    
    start_time = time.time()
    await bridge.start_all_services(services)
    end_time = time.time()
    
    elapsed = end_time - start_time
    avg_per_service = elapsed / len(services)
    
    print(f"✓ Started {len(services)} services in {elapsed:.3f}s")
    print(f"  Average per service: {avg_per_service:.3f}s")
    
    await bridge.shutdown()
    
    return {
        "total_time": elapsed,
        "avg_per_service": avg_per_service,
        "services_count": len(services)
    }


async def benchmark_event_throughput():
    """Benchmark event publishing throughput"""
    print("\n📊 Benchmarking Event Throughput")
    print("=" * 70)
    
    bridge = EnhancedNISBridge(use_zeromq=False)
    await bridge.initialize()
    
    num_events = 1000
    
    start_time = time.time()
    for i in range(num_events):
        await bridge.publish_event("benchmark/test", {"index": i})
    end_time = time.time()
    
    elapsed = end_time - start_time
    throughput = num_events / elapsed
    
    print(f"✓ Published {num_events} events in {elapsed:.3f}s")
    print(f"  Throughput: {throughput:.0f} events/second")
    
    await bridge.shutdown()
    
    return {
        "events_count": num_events,
        "total_time": elapsed,
        "throughput": throughput
    }


async def benchmark_memory_usage():
    """Benchmark memory usage"""
    print("\n📊 Benchmarking Memory Usage")
    print("=" * 70)
    
    process = psutil.Process()
    
    # Baseline
    baseline_mem = process.memory_info().rss / (1024 * 1024)
    print(f"Baseline memory: {baseline_mem:.1f} MB")
    
    # With bridge
    bridge = EnhancedNISBridge(use_zeromq=False)
    await bridge.initialize()
    
    init_mem = process.memory_info().rss / (1024 * 1024)
    print(f"After initialization: {init_mem:.1f} MB (+{init_mem - baseline_mem:.1f} MB)")
    
    # With services
    services = ["vision", "memory", "reasoning", "emotion", "action"]
    await bridge.start_all_services(services)
    
    services_mem = process.memory_info().rss / (1024 * 1024)
    print(f"After starting services: {services_mem:.1f} MB (+{services_mem - init_mem:.1f} MB)")
    
    await bridge.shutdown()
    
    return {
        "baseline_mb": baseline_mem,
        "with_init_mb": init_mem,
        "with_services_mb": services_mem,
        "overhead_mb": services_mem - baseline_mem
    }


async def benchmark_health_checks():
    """Benchmark health check performance"""
    print("\n📊 Benchmarking Health Checks")
    print("=" * 70)
    
    bridge = EnhancedNISBridge(use_zeromq=False)
    await bridge.initialize()
    
    services = ["vision", "memory", "reasoning"]
    await bridge.start_all_services(services)
    
    num_checks = 100
    
    start_time = time.time()
    for _ in range(num_checks):
        for service_name in services:
            await bridge.orchestrator.health_check(service_name)
    end_time = time.time()
    
    elapsed = end_time - start_time
    checks_per_second = (num_checks * len(services)) / elapsed
    
    print(f"✓ Performed {num_checks * len(services)} health checks in {elapsed:.3f}s")
    print(f"  Rate: {checks_per_second:.0f} checks/second")
    
    await bridge.shutdown()
    
    return {
        "total_checks": num_checks * len(services),
        "total_time": elapsed,
        "rate": checks_per_second
    }


async def run_all_benchmarks():
    """Run all benchmarks"""
    print("\n" + "=" * 70)
    print("NeuroLinux NIS Bridge - Performance Benchmarks")
    print("Phase 0 - Week 2")
    print("=" * 70)
    
    results = {}
    
    # Run benchmarks
    results["startup"] = await benchmark_service_startup()
    await asyncio.sleep(0.5)
    
    results["throughput"] = await benchmark_event_throughput()
    await asyncio.sleep(0.5)
    
    results["memory"] = await benchmark_memory_usage()
    await asyncio.sleep(0.5)
    
    results["health_checks"] = await benchmark_health_checks()
    
    # Summary
    print("\n" + "=" * 70)
    print("BENCHMARK SUMMARY")
    print("=" * 70)
    
    print(f"\n🚀 Service Startup:")
    print(f"   • {results['startup']['services_count']} services in {results['startup']['total_time']:.3f}s")
    print(f"   • Average: {results['startup']['avg_per_service']:.3f}s per service")
    
    print(f"\n📡 Event Throughput:")
    print(f"   • {results['throughput']['throughput']:.0f} events/second")
    
    print(f"\n💾 Memory Usage:")
    print(f"   • Baseline: {results['memory']['baseline_mb']:.1f} MB")
    print(f"   • With services: {results['memory']['with_services_mb']:.1f} MB")
    print(f"   • Overhead: {results['memory']['overhead_mb']:.1f} MB")
    
    print(f"\n❤️  Health Checks:")
    print(f"   • {results['health_checks']['rate']:.0f} checks/second")
    
    # Performance targets
    print("\n" + "=" * 70)
    print("PERFORMANCE TARGETS")
    print("=" * 70)
    
    startup_ok = results['startup']['avg_per_service'] < 0.5
    throughput_ok = results['throughput']['throughput'] > 100
    memory_ok = results['memory']['overhead_mb'] < 100
    health_ok = results['health_checks']['rate'] > 50
    
    print(f"✓ Service startup < 0.5s:  {'PASS ✅' if startup_ok else 'FAIL ❌'}")
    print(f"✓ Throughput > 100 ev/s:   {'PASS ✅' if throughput_ok else 'FAIL ❌'}")
    print(f"✓ Memory overhead < 100MB: {'PASS ✅' if memory_ok else 'FAIL ❌'}")
    print(f"✓ Health checks > 50/s:    {'PASS ✅' if health_ok else 'FAIL ❌'}")
    
    all_pass = all([startup_ok, throughput_ok, memory_ok, health_ok])
    
    print("\n" + "=" * 70)
    print(f"OVERALL: {'ALL TESTS PASSED ✅' if all_pass else 'SOME TESTS FAILED ⚠️'}")
    print("=" * 70 + "\n")
    
    return results


if __name__ == "__main__":
    asyncio.run(run_all_benchmarks())
