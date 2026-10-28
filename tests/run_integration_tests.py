#!/usr/bin/env python3
"""Automated integration test runner for RDesign MCP server."""

import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Tuple

class RDesignMCPTestRunner:
    """Test runner for RDesign MCP server integration."""

    def __init__(self, server_path: str):
        self.server_path = Path(server_path)
        self.project_root = self.server_path.parent.parent
        self.results = {
            "test_date": datetime.now().isoformat(),
            "server_path": str(server_path),
            "project_root": str(self.project_root),
            "tests": {},
            "issues": [],
            "summary": {}
        }

        # Test data
        self.test_files = {
            "sample_pdb": self.project_root / "examples" / "data" / "sample.pdb",
            "example_pdb": self.project_root / "examples" / "example.pdb"
        }

    def run_all_tests(self) -> Dict[str, Any]:
        """Run complete test suite."""
        print("🚀 Starting RDesign MCP Server Integration Tests")
        print(f"📁 Project root: {self.project_root}")
        print(f"🖥️  Server path: {self.server_path}")

        # Test categories
        tests = [
            ("server_startup", self.test_server_startup),
            ("tool_listing", self.test_tool_listing),
            ("sync_tools", self.test_sync_tools),
            ("job_management", self.test_job_management),
            ("error_handling", self.test_error_handling),
            ("file_validation", self.test_file_validation)
        ]

        for test_name, test_func in tests:
            print(f"\n📋 Running {test_name}...")
            try:
                result = test_func()
                self.results["tests"][test_name] = result
                status = "✅ PASSED" if result.get("status") == "passed" else "❌ FAILED"
                print(f"   {status}: {result.get('message', 'No message')}")
            except Exception as e:
                self.results["tests"][test_name] = {
                    "status": "error",
                    "error": str(e),
                    "message": f"Test execution failed: {e}"
                }
                print(f"   ❌ ERROR: {e}")

        self.generate_summary()
        return self.results

    def test_server_startup(self) -> Dict[str, Any]:
        """Test that server starts and imports correctly."""
        try:
            # Test import
            result = subprocess.run([
                sys.executable, "-c", "from src.server import mcp; print('OK')"
            ], capture_output=True, text=True, timeout=30, cwd=self.project_root)

            if result.returncode != 0:
                return {
                    "status": "failed",
                    "message": "Server import failed",
                    "stderr": result.stderr,
                    "stdout": result.stdout
                }

            # Test job manager import
            result = subprocess.run([
                sys.executable, "-c", "from src.jobs.manager import job_manager; print('Job manager OK')"
            ], capture_output=True, text=True, timeout=30, cwd=self.project_root)

            if result.returncode != 0:
                return {
                    "status": "failed",
                    "message": "Job manager import failed",
                    "stderr": result.stderr
                }

            return {
                "status": "passed",
                "message": "Server and job manager import successfully",
                "details": "Both server.py and job manager load without errors"
            }

        except subprocess.TimeoutExpired:
            return {"status": "failed", "message": "Server startup timeout"}
        except Exception as e:
            return {"status": "failed", "message": f"Server startup error: {e}"}

    def test_tool_listing(self) -> Dict[str, Any]:
        """Test that expected tools are available."""
        try:
            # Count tools using grep
            result = subprocess.run([
                "grep", "-c", "@mcp.tool", str(self.server_path)
            ], capture_output=True, text=True)

            if result.returncode != 0:
                return {"status": "failed", "message": "Failed to count tools"}

            tool_count = int(result.stdout.strip())
            expected_min_tools = 10  # Should have at least 10 tools

            if tool_count >= expected_min_tools:
                return {
                    "status": "passed",
                    "message": f"Found {tool_count} tools (expected >= {expected_min_tools})",
                    "tool_count": tool_count
                }
            else:
                return {
                    "status": "failed",
                    "message": f"Only found {tool_count} tools, expected >= {expected_min_tools}",
                    "tool_count": tool_count
                }

        except Exception as e:
            return {"status": "failed", "message": f"Tool listing error: {e}"}

    def test_sync_tools(self) -> Dict[str, Any]:
        """Test synchronous tools."""
        try:
            # Test validate_rna_structure with valid file
            if not self.test_files["sample_pdb"].exists():
                # Create a minimal test PDB file
                self.test_files["sample_pdb"].parent.mkdir(parents=True, exist_ok=True)
                if self.test_files["example_pdb"].exists():
                    # Copy from example
                    import shutil
                    shutil.copy(self.test_files["example_pdb"], self.test_files["sample_pdb"])
                else:
                    # Create minimal PDB content
                    with open(self.test_files["sample_pdb"], 'w') as f:
                        f.write("ATOM      1  N   ALA A   1      20.154  16.967   4.339  1.00 11.99           N\\n")
                        f.write("ATOM      2  CA  ALA A   1      18.774  17.368   3.911  1.00 12.57           C\\n")
                        f.write("END\\n")

            # Test validation function
            test_script = f'''
import sys
sys.path.insert(0, "src")
from tools.rdesign import validate_rna_structure
result = validate_rna_structure("{self.test_files['sample_pdb']}")
print(result["status"])
'''

            result = subprocess.run([
                sys.executable, "-c", test_script
            ], capture_output=True, text=True, cwd=self.project_root, timeout=30)

            if result.returncode == 0 and "success" in result.stdout:
                return {
                    "status": "passed",
                    "message": "Sync tools working correctly",
                    "details": "validate_rna_structure executed successfully"
                }
            else:
                return {
                    "status": "failed",
                    "message": "Sync tool test failed",
                    "stdout": result.stdout,
                    "stderr": result.stderr
                }

        except Exception as e:
            return {"status": "failed", "message": f"Sync tools error: {e}"}

    def test_job_management(self) -> Dict[str, Any]:
        """Test job management functionality."""
        try:
            # Test job manager basic functions
            test_script = '''
import sys
sys.path.insert(0, "src")
from jobs.manager import job_manager

# Test list_jobs
result = job_manager.list_jobs()
print(f"list_jobs: {result['status']}")

# Test get_job_status for non-existent job
result = job_manager.get_job_status("fake123")
print(f"get_job_status: {'error' if 'error' in result else 'unexpected'}")
'''

            result = subprocess.run([
                sys.executable, "-c", test_script
            ], capture_output=True, text=True, cwd=self.project_root, timeout=30)

            stdout = result.stdout.strip()
            if "list_jobs: success" in stdout and "get_job_status: error" in stdout:
                return {
                    "status": "passed",
                    "message": "Job management functions working",
                    "details": "list_jobs and error handling work correctly"
                }
            else:
                return {
                    "status": "failed",
                    "message": "Job management test failed",
                    "stdout": stdout,
                    "stderr": result.stderr
                }

        except Exception as e:
            return {"status": "failed", "message": f"Job management error: {e}"}

    def test_error_handling(self) -> Dict[str, Any]:
        """Test error handling for invalid inputs."""
        try:
            # Test with non-existent file
            test_script = '''
import sys
sys.path.insert(0, "src")
from tools.rdesign import validate_rna_structure
result = validate_rna_structure("/nonexistent/file.pdb")
print(result["status"])
'''

            result = subprocess.run([
                sys.executable, "-c", test_script
            ], capture_output=True, text=True, cwd=self.project_root, timeout=30)

            if result.returncode == 0 and "error" in result.stdout:
                return {
                    "status": "passed",
                    "message": "Error handling working correctly",
                    "details": "Invalid file paths return appropriate errors"
                }
            else:
                return {
                    "status": "failed",
                    "message": "Error handling test failed",
                    "stdout": result.stdout,
                    "stderr": result.stderr
                }

        except Exception as e:
            return {"status": "failed", "message": f"Error handling test error: {e}"}

    def test_file_validation(self) -> Dict[str, Any]:
        """Test file validation and path handling."""
        try:
            # Ensure test file exists
            if not self.test_files["sample_pdb"].exists():
                return {
                    "status": "failed",
                    "message": "Test data file not found",
                    "details": f"Missing {self.test_files['sample_pdb']}"
                }

            # Test file properties
            file_size = self.test_files["sample_pdb"].stat().st_size
            if file_size > 0:
                return {
                    "status": "passed",
                    "message": "File validation successful",
                    "details": f"Test file exists and has size {file_size} bytes"
                }
            else:
                return {
                    "status": "failed",
                    "message": "Test file is empty",
                    "file_size": file_size
                }

        except Exception as e:
            return {"status": "failed", "message": f"File validation error: {e}"}

    def generate_summary(self):
        """Generate test summary."""
        tests = self.results["tests"]
        total = len(tests)
        passed = sum(1 for t in tests.values() if t.get("status") == "passed")
        failed = sum(1 for t in tests.values() if t.get("status") == "failed")
        errors = sum(1 for t in tests.values() if t.get("status") == "error")

        self.results["summary"] = {
            "total_tests": total,
            "passed": passed,
            "failed": failed,
            "errors": errors,
            "pass_rate": f"{(passed/total)*100:.1f}%" if total > 0 else "0%",
            "overall_status": "PASSED" if failed == 0 and errors == 0 else "FAILED"
        }

    def save_report(self, output_file: str = None):
        """Save test report to file."""
        if output_file is None:
            output_file = f"reports/integration_test_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w') as f:
            json.dump(self.results, f, indent=2)

        print(f"📄 Test report saved to: {output_path}")
        return output_path

def main():
    """Main test runner."""
    if len(sys.argv) > 1:
        server_path = sys.argv[1]
    else:
        server_path = "src/server.py"

    runner = RDesignMCPTestRunner(server_path)
    results = runner.run_all_tests()

    # Print summary
    summary = results["summary"]
    print(f"\n📊 TEST SUMMARY")
    print(f"   Total Tests: {summary['total_tests']}")
    print(f"   Passed: {summary['passed']}")
    print(f"   Failed: {summary['failed']}")
    print(f"   Errors: {summary['errors']}")
    print(f"   Pass Rate: {summary['pass_rate']}")
    print(f"   Overall: {summary['overall_status']}")

    # Save report
    report_file = runner.save_report()

    # Exit with appropriate code
    if summary["overall_status"] == "PASSED":
        print("\n✅ All tests passed!")
        sys.exit(0)
    else:
        print("\n❌ Some tests failed!")
        sys.exit(1)

if __name__ == "__main__":
    main()