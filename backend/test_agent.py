import os
import sys
from app.database import engine, Base, SessionLocal
from app.models import HCP, Interaction
from app.agent import compiled_agent
from langchain_core.messages import HumanMessage

def test_agent_run():
    print("Initializing Database tables...")
    Base.metadata.create_all(bind=engine)
    
    print("Checking database for seeded HCPs...")
    db = SessionLocal()
    try:
        count = db.query(HCP).count()
        print(f"Current HCP count in database: {count}")
        if count == 0:
            print("Seeding mock HCPs...")
            hcp = HCP(
                name="Dr. John Smith", 
                specialty="Cardiology", 
                clinic_name="Mercy Health Center", 
                location="New York, NY"
            )
            db.add(hcp)
            db.commit()
            print("Mock HCP seeded successfully.")
    finally:
        db.close()
        
    print("\nRunning simulated user query through LangGraph:")
    user_query = "Today I met Dr. John Smith. We discussed Lantus and Jardiance. The meeting was positive."
    print(f"Query: '{user_query}'")
    
    # State graph invocation
    initial_state = {
        "messages": [HumanMessage(content=user_query)],
        "form_state": {
            "hcpName": "",
            "hcpSpecialty": "",
            "clinicName": "",
            "date": "",
            "sentiment": "",
            "productsDiscussed": [],
            "summary": "",
            "materialsShared": [],
            "followUpDate": "",
            "nextAction": ""
        },
        "tool_run_history": [],
        "api_key": "",
        "use_mock": True
    }
    
    result = compiled_agent.invoke(initial_state)
    
    print("\nLangGraph Execution Results:")
    print("-" * 50)
    print(f"Final Message:\n{result['messages'][-1].content}")
    print("-" * 50)
    print("Updated Form State:")
    for k, v in result["form_state"].items():
        print(f"  {k}: {v}")
    print("-" * 50)
    print(f"Executed Tools: {result.get('tool_run_history', [])}")
    
    # Ensure tool log_interaction and search_hcp_profile were triggered
    assert "log_interaction" in result.get("tool_run_history", [])
    assert "search_hcp_profile" in result.get("tool_run_history", [])
    print("\n[SUCCESS] Verification Successful! LangGraph compiled and processed state successfully.")

if __name__ == "__main__":
    test_agent_run()
