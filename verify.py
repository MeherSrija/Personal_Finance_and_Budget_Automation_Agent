"""
Verification script for Personal Finance Agent
Run this to verify all components are working correctly
"""
import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / 'src'))

def print_section(title):
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)

def test_imports():
    """Test that all required modules can be imported"""
    print_section("Testing Imports")
    
    try:
        import pandas
        print("[OK] pandas")
    except ImportError as e:
        print(f"[FAIL] pandas: {e}")
        return False
    
    try:
        import sklearn
        print("[OK] scikit-learn")
    except ImportError as e:
        print(f"[FAIL] scikit-learn: {e}")
        return False
    
    try:
        import matplotlib
        print("[OK] matplotlib")
    except ImportError as e:
        print(f"[FAIL] matplotlib: {e}")
        return False
    
    try:
        from memory import InMemorySessionService, MemoryBank
        print("[OK] memory module")
    except ImportError as e:
        print(f"[FAIL] memory module: {e}")
        return False
    
    try:
        from observability import setup_logging
        print("[OK] observability module")
    except ImportError as e:
        print(f"[FAIL] observability module: {e}")
        return False
    
    try:
        from agents_skeleton import CoordinatorAgent
        print("[OK] agents_skeleton module")
    except ImportError as e:
        print(f"[FAIL] agents_skeleton module: {e}")
        return False
    
    return True

def test_data_exists():
    """Test that sample data exists"""
    print_section("Testing Sample Data")
    
    data_path = Path("sample_data") / "sample_transactions.csv"
    if data_path.exists():
        print(f"[OK] Sample data found: {data_path}")
        return True
    else:
        print(f"[FAIL] Sample data not found: {data_path}")
        return False

def test_output_dir():
    """Test that output directory can be created"""
    print_section("Testing Output Directory")
    
    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)
    
    if output_dir.exists():
        print(f"[OK] Output directory ready: {output_dir}")
        return True
    else:
        print(f"[FAIL] Could not create output directory")
        return False

def test_basic_pipeline():
    """Test basic pipeline execution"""
    print_section("Testing Basic Pipeline")
    
    try:
        from memory import InMemorySessionService, MemoryBank
        from observability import setup_logging
        from agents_skeleton import CoordinatorAgent
        
        # Setup
        setup_logging()
        ss = InMemorySessionService()
        mb = MemoryBank()
        coord = CoordinatorAgent(ss, mb)
        
        print("[OK] Coordinator agent created")
        
        # Test ingestion
        data_path = "sample_data/sample_transactions.csv"
        print(f"[OK] Testing with: {data_path}")
        
        # Run pipeline
        report_path = coord.run_monthly_pipeline(
            csv_path=data_path,
            out_dir="output",
            monthly_income=3500
        )
        
        if Path(report_path).exists():
            print(f"[OK] Pipeline completed successfully")
            print(f"[OK] Report generated: {report_path}")
            return True
        else:
            print(f"[FAIL] Report not found: {report_path}")
            return False
            
    except Exception as e:
        print(f"[FAIL] Pipeline failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_tools():
    """Test tool system"""
    print_section("Testing Tool System")
    
    try:
        from tools.base import get_tool_registry
        from tools.csv_tool import CSVIngestionTool
        
        registry = get_tool_registry()
        csv_tool = CSVIngestionTool()
        
        print("[OK] Tool registry working")
        print("[OK] CSV ingestion tool loaded")
        
        # Test CSV tool
        result = csv_tool.execute({
            "file_path": "sample_data/sample_transactions.csv"
        })
        
        if result.get("success"):
            print(f"[OK] CSV tool executed successfully")
            print(f"   Transactions loaded: {len(result['result']['transactions'])}")
            return True
        else:
            print(f"[FAIL] CSV tool failed: {result.get('error')}")
            return False
            
    except Exception as e:
        print(f"[FAIL] Tool test failed: {e}")
        return False

def test_observability():
    """Test observability features"""
    print_section("Testing Observability")
    
    try:
        from observability import RequestContext, get_global_metrics
        
        # Create request context
        ctx = RequestContext()
        print(f"[OK] Request context created: {ctx.request_id}")
        
        # Get metrics
        metrics = get_global_metrics()
        print(f"[OK] Global metrics accessible")
        
        return True
        
    except Exception as e:
        print(f"[FAIL] Observability test failed: {e}")
        return False

def test_a2a_protocol():
    """Test A2A protocol"""
    print_section("Testing A2A Protocol")
    
    try:
        from protocols.a2a import A2AMessage, MessageType, A2ARequest
        import uuid
        
        # Create test request
        msg = A2ARequest(
            message_id=str(uuid.uuid4()),
            message_type=MessageType.REQUEST,
            sender="TestScript",
            recipient="IngestAgent",
            action="ingest_csv",
            parameters={"file_path": "test.csv"}
        )
        
        print(f"OK A2A request created: {msg.message_id}")
        print(f"OK Message type: {msg.message_type}")
        print(f"OK Action: {msg.action}")
        
        # Test serialization
        msg_dict = msg.to_dict()
        print(f"OK Message serialization working")
        
        return True
        
    except Exception as e:
        print(f"FAIL A2A protocol test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all verification tests"""
    print("\n" + "=" * 60)
    print("  Personal Finance Agent - Verification Script")
    print("=" * 60)
    
    results = {
        "Imports": test_imports(),
        "Sample Data": test_data_exists(),
        "Output Directory": test_output_dir(),
        "Tool System": test_tools(),
        "Observability": test_observability(),
        "A2A Protocol": test_a2a_protocol(),
        "Basic Pipeline": test_basic_pipeline(),
    }
    
    print_section("Verification Summary")
    
    all_passed = True
    for test_name, passed in results.items():
        status = "[OK] PASS" if passed else "[FAIL] FAIL"
        print(f"{status} - {test_name}")
        if not passed:
            all_passed = False
    
    print("\n" + "=" * 60)
    if all_passed:
        print("  SUCCESS - ALL TESTS PASSED - System is working correctly!")
        print("  Ready for submission")
    else:
        print("  WARNING - SOME TESTS FAILED - Please review errors above")
        print("  Check QUICKSTART.md for troubleshooting")
    print("=" * 60 + "\n")
    
    return 0 if all_passed else 1

if __name__ == "__main__":
    sys.exit(main())

