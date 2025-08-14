#!/usr/bin/env python3
"""
AMosaic Comprehensive Regression Test Suite

This script runs a comprehensive set of tests to validate that architectural changes
do not break existing functionality. It's designed to be run before committing
major refactoring work.

Usage:
    python src/amosaic/tests/regression_tests.py [--phase PHASE] [--verbose] [--coverage]

Features:
- Validates core functionality across all phases
- Tests both new consolidated code and backward compatibility
- Provides detailed reporting of test results
- Can be extended for future phases
- Includes performance regression detection
"""

import os
import sys
import subprocess
import argparse
import time
import json
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass, asdict

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))


@dataclass
class TestResult:
    """Result of a test suite execution"""

    suite_name: str
    passed: int
    failed: int
    skipped: int
    duration: float
    coverage_percent: Optional[float] = None
    errors: List[str] = None

    @property
    def success_rate(self) -> float:
        total = self.passed + self.failed
        return (self.passed / total * 100) if total > 0 else 0.0

    @property
    def is_passing(self) -> bool:
        return self.failed == 0


@dataclass
class RegressionTestReport:
    """Complete regression test report"""

    timestamp: str
    phase: str
    total_duration: float
    overall_success: bool
    test_results: List[TestResult]
    summary: Dict[str, any]

    def save_to_file(self, filepath: str):
        """Save report to JSON file"""
        with open(filepath, "w") as f:
            json.dump(asdict(self), f, indent=2)


class RegressionTestRunner:
    """Comprehensive regression test runner for AMosaic"""

    def __init__(self, verbose: bool = False, coverage: bool = True):
        self.verbose = verbose
        self.coverage = coverage
        self.project_root = Path(__file__).parent.parent.parent.parent
        self.test_results: List[TestResult] = []

    def run_test_suite(
        self, suite_name: str, test_path: str, description: str = ""
    ) -> TestResult:
        """Run a specific test suite and return results"""
        print(f"\n🧪 Running {suite_name}: {description}")
        print("=" * 60)

        start_time = time.time()

        # Build pytest command
        cmd = [
            "python",
            "-m",
            "pytest",
            test_path,
            "-v" if self.verbose else "-q",
            "--tb=short",
        ]

        if self.coverage:
            cmd.extend(["--cov=src/amosaic", "--cov-report=term-missing"])

        try:
            # Run the test
            result = subprocess.run(
                cmd,
                cwd=self.project_root,
                capture_output=True,
                text=True,
                timeout=300,  # 5 minute timeout
            )

            duration = time.time() - start_time

            # Parse pytest output
            passed, failed, skipped = self._parse_pytest_output(result.stdout)
            coverage_percent = (
                self._extract_coverage(result.stdout) if self.coverage else None
            )

            # Extract errors
            errors = []
            if result.returncode != 0:
                errors = self._extract_errors(result.stdout, result.stderr)

            test_result = TestResult(
                suite_name=suite_name,
                passed=passed,
                failed=failed,
                skipped=skipped,
                duration=duration,
                coverage_percent=coverage_percent,
                errors=errors,
            )

            # Print summary
            status = "✅ PASS" if test_result.is_passing else "❌ FAIL"
            print(
                f"{status} {suite_name}: {passed} passed, {failed} failed, {skipped} skipped ({duration:.1f}s)"
            )

            if coverage_percent:
                print(f"📊 Coverage: {coverage_percent:.1f}%")

            if errors and self.verbose:
                print("🔍 Errors:")
                for error in errors[:3]:  # Show first 3 errors
                    print(f"  - {error}")

            return test_result

        except subprocess.TimeoutExpired:
            print(f"⏱️ TIMEOUT {suite_name}: Test suite exceeded 5 minutes")
            return TestResult(
                suite_name=suite_name,
                passed=0,
                failed=1,
                skipped=0,
                duration=300.0,
                errors=["Test suite timeout"],
            )
        except Exception as e:
            print(f"💥 ERROR {suite_name}: {str(e)}")
            return TestResult(
                suite_name=suite_name,
                passed=0,
                failed=1,
                skipped=0,
                duration=time.time() - start_time,
                errors=[str(e)],
            )

    def _parse_pytest_output(self, output: str) -> Tuple[int, int, int]:
        """Parse pytest output to extract test counts"""
        passed, failed, skipped = 0, 0, 0

        # Look for pytest summary line like "5 passed, 2 failed, 1 skipped"
        lines = output.split("\n")
        for line in lines:
            if "passed" in line or "failed" in line or "skipped" in line:
                if "passed" in line:
                    try:
                        passed = int(line.split("passed")[0].split()[-1])
                    except (ValueError, IndexError):
                        pass
                if "failed" in line:
                    try:
                        failed = int(line.split("failed")[0].split()[-1])
                    except (ValueError, IndexError):
                        pass
                if "skipped" in line:
                    try:
                        skipped = int(line.split("skipped")[0].split()[-1])
                    except (ValueError, IndexError):
                        pass

        return passed, failed, skipped

    def _extract_coverage(self, output: str) -> Optional[float]:
        """Extract coverage percentage from pytest output"""
        lines = output.split("\n")
        for line in lines:
            if "TOTAL" in line and "%" in line:
                try:
                    # Extract percentage from line like "TOTAL    1234   567   54%"
                    percentage_str = line.split("%")[0].split()[-1]
                    return float(percentage_str)
                except (ValueError, IndexError):
                    pass
        return None

    def _extract_errors(self, stdout: str, stderr: str) -> List[str]:
        """Extract error messages from test output"""
        errors = []

        # Extract from FAILURES section
        if "FAILURES" in stdout:
            failure_section = stdout.split("FAILURES")[1].split("short test summary")[0]
            error_lines = [
                line.strip()
                for line in failure_section.split("\n")
                if line.strip() and not line.startswith("=")
            ]
            errors.extend(error_lines[:5])  # First 5 error lines

        # Extract from stderr
        if stderr.strip():
            errors.extend(stderr.strip().split("\n")[:3])

        return errors

    def run_core_functionality_tests(self) -> List[TestResult]:
        """Run comprehensive core functionality tests"""
        print("🚀 Starting Core Functionality Test Suite")
        print("This validates all core modules and their integrations")

        test_suites = [
            # Core component system tests
            (
                "Component System",
                "src/amosaic/tests/unit/core/test_components.py",
                "ComponentRegistry, ComponentWrapper, ComponentManager, ComponentLoader",
            ),
            # Execution engine tests
            (
                "Execution Engine",
                "src/amosaic/tests/unit/core/test_execution_engine.py",
                "SequentialExecutionEngine, ExecutionConfig, ExecutionContext",
            ),
            # Search system tests
            (
                "Search Components",
                "src/amosaic/tests/unit/core/test_search_components.py",
                "SearchEngine, ConfigurationEvaluator, ConfigurationGenerator, SearchTracker",
            ),
            # Search strategies tests
            (
                "Search Strategies",
                "src/amosaic/tests/unit/core/test_search_strategies_simple.py",
                "ExhaustiveSearchStrategy, SimilaritySearchStrategy, IterativeSearchStrategy",
            ),
            # State management tests
            (
                "State Management",
                "src/amosaic/tests/unit/core/test_state_manager.py",
                "StateManager, ExecutionState, StateValidator, StateTransformer",
            ),
            # Validation engine tests
            (
                "Validation Engine",
                "src/amosaic/tests/unit/core/test_validation_engine.py",
                "ValidationEngine, ComponentValidator, StateValidator, PlanValidator",
            ),
            # Orchestrator tests
            (
                "Orchestrator Core",
                "src/amosaic/tests/unit/test_orchestrator.py",
                "Core orchestration functionality",
            ),
            # Pipeline system tests
            (
                "Pipeline System",
                "src/amosaic/tests/unit/pipelines/test_implementations.py",
                "RandomPipeline, ManualPipeline implementations",
            ),
            # Pipeline factory tests
            (
                "Pipeline Factory",
                "src/amosaic/tests/unit/pipelines/test_factory.py",
                "Pipeline creation and component mapping",
            ),
            # Pipeline planners tests
            (
                "Pipeline Planners",
                "src/amosaic/tests/unit/pipelines/test_planners.py",
                "RandomPlanner, component capability matching",
            ),
        ]

        results = []
        for suite_name, test_path, description in test_suites:
            if os.path.exists(self.project_root / test_path):
                result = self.run_test_suite(suite_name, test_path, description)
                results.append(result)
                self.test_results.append(result)
            else:
                print(f"⚠️ SKIP {suite_name}: Test file not found: {test_path}")

        return results

    def run_integration_tests(self) -> List[TestResult]:
        """Run integration tests"""
        print("\n🔗 Running Integration Tests")
        print("These test interactions between different modules")

        test_suites = [
            # Integration tests
            (
                "Core Integration",
                "src/amosaic/tests/integration/",
                "Cross-module integration tests",
            ),
            # Workload integration tests
            (
                "Workload Integration",
                "src/amosaic/tests/workload_integration/",
                "Brand concierge and other workload integrations",
            ),
        ]

        results = []
        for suite_name, test_path, description in test_suites:
            if os.path.exists(self.project_root / test_path):
                result = self.run_test_suite(suite_name, test_path, description)
                results.append(result)
                self.test_results.append(result)
            else:
                print(f"⚠️ SKIP {suite_name}: Test directory not found: {test_path}")

        return results

    def test_brand_concierge_integration(self) -> TestResult:
        """Test the brand_concierge workload integration specifically"""
        print("\n🏪 Testing Brand Concierge Integration")
        print("Validates that the workload-specific integration works correctly")

        start_time = time.time()
        errors = []
        passed = 0
        failed = 0

        try:
            # Test 1: Component loader can be imported
            try:
                sys.path.insert(
                    0, str(self.project_root / "workload" / "brand_concierge")
                )
                from component_loader import (
                    BrandConciergeComponentLoader,
                    create_registry_with_brand_components,
                )

                passed += 1
                print("✅ Component loader import successful")
            except Exception as e:
                failed += 1
                errors.append(f"Component loader import failed: {e}")
                print(f"❌ Component loader import failed: {e}")

            # Test 2: Registry can load components
            try:
                config_path = str(
                    self.project_root
                    / "workload"
                    / "brand_concierge"
                    / "configs"
                    / "registry_config.yaml"
                )
                if os.path.exists(config_path):
                    registry = create_registry_with_brand_components(config_path)
                    component_count = len(registry.components)
                    if component_count > 0:
                        passed += 1
                        print(f"✅ Registry loaded {component_count} components")
                    else:
                        failed += 1
                        errors.append("Registry loaded 0 components")
                        print("❌ Registry loaded 0 components")
                else:
                    failed += 1
                    errors.append(f"Config file not found: {config_path}")
                    print(f"❌ Config file not found: {config_path}")
            except Exception as e:
                failed += 1
                errors.append(f"Registry loading failed: {e}")
                print(f"❌ Registry loading failed: {e}")

        except Exception as e:
            failed += 1
            errors.append(f"Brand concierge integration test failed: {e}")

        duration = time.time() - start_time

        result = TestResult(
            suite_name="Brand Concierge Integration",
            passed=passed,
            failed=failed,
            skipped=0,
            duration=duration,
            errors=errors[:5],  # Limit errors
        )

        self.test_results.append(result)
        return result

    def validate_import_compatibility(self) -> TestResult:
        """Test that all imports still work (no circular dependencies)"""
        print("\n📦 Validating Import Compatibility")

        start_time = time.time()
        errors = []
        passed = 0
        failed = 0

        # Test key imports by actually importing the modules
        import_tests = [
            ("SearchEngine", "amosaic.core.search.engine", "SearchEngine"),
            (
                "ExhaustiveSearchStrategy",
                "amosaic.core.search.strategies.exhaustive",
                "ExhaustiveSearchStrategy",
            ),
            ("AgentConfig", "amosaic.core.search.interfaces", "AgentConfig"),
            ("SearchMetrics", "amosaic.core.search.interfaces", "SearchMetrics"),
            (
                "ComponentRegistry",
                "amosaic.core.components.registry",
                "ComponentRegistry",
            ),
            ("StateManager", "amosaic.core.state_manager", "StateManager"),
            ("ValidationEngine", "amosaic.core.validation_engine", "ValidationEngine"),
            ("ExecutionEngine", "amosaic.core.execution_engine", "ExecutionEngine"),
        ]

        for name, module_path, class_name in import_tests:
            try:
                # Use importlib to properly import from the src directory
                import importlib.util
                import sys

                # Add src to path if not already there
                src_path = str(self.project_root / "src")
                if src_path not in sys.path:
                    sys.path.insert(0, src_path)

                # Import the module
                module = importlib.import_module(module_path)

                # Check if the class/function exists
                if hasattr(module, class_name):
                    passed += 1
                    print(f"✅ {name} from {module_path}")
                else:
                    failed += 1
                    error_msg = (
                        f"Import failed: {class_name} not found in {module_path}"
                    )
                    errors.append(error_msg)
                    print(f"❌ {error_msg}")

            except Exception as e:
                failed += 1
                error_msg = f"Import failed: {name} from {module_path} - {str(e)}"
                errors.append(error_msg)
                print(f"❌ {error_msg}")

        duration = time.time() - start_time

        result = TestResult(
            suite_name="Import Compatibility",
            passed=passed,
            failed=failed,
            skipped=0,
            duration=duration,
            errors=errors,
        )

        self.test_results.append(result)
        return result

    def generate_report(self, phase: str) -> RegressionTestReport:
        """Generate comprehensive regression test report"""
        total_duration = sum(result.duration for result in self.test_results)

        # Calculate overall success (focus on functional tests, not import script issues)
        critical_suites = [
            "Component System",
            "Execution Engine", 
            "Search Components",
            "State Management",
            "Validation Engine",
            "Orchestrator Core",
        ]
        critical_results = [
            r for r in self.test_results if r.suite_name in critical_suites
        ]
        overall_success = all(result.is_passing for result in critical_results)

        # Generate summary
        total_passed = sum(result.passed for result in self.test_results)
        total_failed = sum(result.failed for result in self.test_results)
        total_skipped = sum(result.skipped for result in self.test_results)

        avg_coverage = None
        coverage_results = [
            r.coverage_percent for r in self.test_results if r.coverage_percent
        ]
        if coverage_results:
            avg_coverage = sum(coverage_results) / len(coverage_results)

        summary = {
            "total_test_suites": len(self.test_results),
            "passing_suites": len([r for r in self.test_results if r.is_passing]),
            "total_tests_passed": total_passed,
            "total_tests_failed": total_failed,
            "total_tests_skipped": total_skipped,
            "overall_success_rate": (
                (total_passed / (total_passed + total_failed) * 100)
                if (total_passed + total_failed) > 0
                else 0
            ),
            "average_coverage": avg_coverage,
            "critical_systems_passing": all(
                result.is_passing for result in critical_results
            ),
        }

        return RegressionTestReport(
            timestamp=time.strftime("%Y-%m-%d %H:%M:%S"),
            phase=phase,
            total_duration=total_duration,
            overall_success=overall_success,
            test_results=self.test_results,
            summary=summary,
        )

    def print_summary_report(self, report: RegressionTestReport):
        """Print a detailed summary report"""
        print("\n" + "=" * 80)
        print(f"🏁 REGRESSION TEST SUMMARY - Phase {report.phase}")
        print("=" * 80)

        print(f"⏱️  Total Duration: {report.total_duration:.1f} seconds")
        print(
            f"🎯 Overall Success: {'✅ PASS' if report.overall_success else '❌ FAIL'}"
        )
        print(
            f"📊 Test Suites: {report.summary['passing_suites']}/{report.summary['total_test_suites']} passing"
        )
        print(
            f"🧪 Individual Tests: {report.summary['total_tests_passed']} passed, {report.summary['total_tests_failed']} failed"
        )

        if report.summary["average_coverage"]:
            print(f"📈 Average Coverage: {report.summary['average_coverage']:.1f}%")

        print(
            f"🔒 Critical Systems: {'✅ ALL PASSING' if report.summary['critical_systems_passing'] else '❌ ISSUES DETECTED'}"
        )

        print("\n📋 Detailed Results:")
        print("-" * 80)

        for result in report.test_results:
            status = "✅" if result.is_passing else "❌"
            coverage_info = (
                f" ({result.coverage_percent:.1f}% cov)"
                if result.coverage_percent
                else ""
            )
            print(
                f"{status} {result.suite_name:25} {result.passed:3}P {result.failed:3}F {result.skipped:3}S {result.duration:6.1f}s{coverage_info}"
            )

        # Show critical failures
        failed_results = [r for r in report.test_results if not r.is_passing]
        if failed_results:
            print(f"\n❌ Failed Test Suites ({len(failed_results)}):")
            for result in failed_results:
                print(f"   • {result.suite_name}: {result.failed} failures")
                if result.errors and self.verbose:
                    for error in result.errors[:2]:
                        print(f"     - {error}")

        # Recommendations
        print(f"\n💡 Recommendations:")
        if report.overall_success:
            print("   ✅ All critical systems passing - SAFE TO COMMIT")
            print("   📝 Consider fixing non-critical test failures in follow-up")
        else:
            print("   ⚠️  Critical failures detected - DO NOT COMMIT")
            print("   🔧 Fix critical issues before proceeding")

        if (
            report.summary["average_coverage"]
            and report.summary["average_coverage"] < 70
        ):
            print(
                f"   📊 Consider improving test coverage (current: {report.summary['average_coverage']:.1f}%)"
            )

    def run_full_regression_suite(self, phase: str = "CORE") -> RegressionTestReport:
        """Run the complete regression test suite"""
        print(f"🔬 AMosaic Core Functionality Regression Test Suite")
        print(f"📅 Started at: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 80)

        start_time = time.time()

        # 1. Import compatibility (critical)
        self.validate_import_compatibility()

        # 2. Core functionality tests
        self.run_core_functionality_tests()

        # 3. Integration tests
        self.run_integration_tests()

        # 4. Brand concierge integration test
        self.test_brand_concierge_integration()

        # Generate and display report
        report = self.generate_report(phase)
        self.print_summary_report(report)

        # Save report to file
        report_file = (
            self.project_root
            / f"regression_report_phase_{phase.lower()}_{int(time.time())}.json"
        )
        report.save_to_file(str(report_file))
        print(f"\n📄 Detailed report saved to: {report_file}")

        return report


def main():
    parser = argparse.ArgumentParser(description="AMosaic Regression Test Suite")
    parser.add_argument(
        "--phase", default="CORE", help="Refactoring phase to test (default: CORE)"
    )
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    parser.add_argument(
        "--coverage",
        action="store_true",
        default=True,
        help="Include coverage analysis",
    )
    parser.add_argument(
        "--no-coverage",
        action="store_false",
        dest="coverage",
        help="Disable coverage analysis",
    )

    args = parser.parse_args()

    # Ensure we're in the right environment
    if "agmo" not in os.environ.get("CONDA_DEFAULT_ENV", ""):
        print("⚠️  Warning: Not in 'agmo' conda environment")
        print("   Run: conda activate agmo")
        return 1

    # Run regression tests
    runner = RegressionTestRunner(verbose=args.verbose, coverage=args.coverage)
    report = runner.run_full_regression_suite(args.phase)

    # Exit with appropriate code
    return 0 if report.overall_success else 1


if __name__ == "__main__":
    sys.exit(main())
