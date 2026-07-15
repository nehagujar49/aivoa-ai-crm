import os
from typing import List, Dict, Any
from fastapi import FastAPI, Depends, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from pydantic import BaseModel

from .database import engine, Base, get_db
from .models import HCP, Interaction
from .agent import compiled_agent
from langchain_core.messages import HumanMessage, AIMessage, ToolMessage

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="AI-First CRM HCP Module API")

# Setup CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Seed database with mock HCP profiles (upsert by name)
@app.on_event("startup")
def seed_database():
    db = next(get_db())
    try:
        mock_hcps = [
            {"name": "Dr. John Smith",    "specialty": "Cardiology",    "clinic_name": "Mercy Health Center",      "location": "New York, NY",      "email": "john.smith@mercy.com",   "phone": "555-0192"},
            {"name": "Dr. Jane Patel",    "specialty": "Endocrinology", "clinic_name": "Metro Diabetes Clinic",    "location": "Chicago, IL",       "email": "jane.patel@metro.com",   "phone": "555-0283"},
            {"name": "Dr. Robert Chen",   "specialty": "Pediatrics",    "clinic_name": "Childrens Hospital",       "location": "San Francisco, CA", "email": "rchen@childrens.org",    "phone": "555-0374"},
            {"name": "Dr. Sarah Jenkins", "specialty": "Oncology",      "clinic_name": "Crestview Cancer Center",  "location": "Boston, MA",        "email": "sjenkins@crestview.org", "phone": "555-0465"},
            {"name": "Dr. William Vance", "specialty": "Neurology",     "clinic_name": "Neuro Care Center",        "location": "Houston, TX",       "email": "wvance@neurocare.com",   "phone": "555-0556"},
        ]
        added = 0
        for hcp_data in mock_hcps:
            existing = db.query(HCP).filter(HCP.name == hcp_data["name"]).first()
            if not existing:
                db.add(HCP(**hcp_data))
                added += 1
        if added:
            db.commit()
            print(f"Database seeded: {added} HCP(s) added.")
        else:
            print("Database already has all mock HCP profiles.")
    except Exception as e:
        print(f"Error seeding database: {e}")
    finally:
        db.close()

# Pydantic Schemas
class MessageModel(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    messages: List[MessageModel]
    form_state: Dict[str, Any]
    groq_api_key: str = ""
    use_mock: bool = True

class InteractionCreate(BaseModel):
    hcp_name: str
    date: str
    sentiment: str = ""
    products_discussed: List[str] = []
    summary: str = ""
    materials_shared: List[str] = []
    follow_up_date: str = ""
    next_action: str = ""

# API Endpoints
@app.get("/")
def read_root():
    return {"message": "HCP CRM Log Interaction Backend is Running!"}

@app.post("/api/chat")
def chat_endpoint(request: ChatRequest):
    # Convert input messages to LangChain objects
    langchain_messages = []
    for msg in request.messages:
        if msg.role == "user":
            langchain_messages.append(HumanMessage(content=msg.content))
        elif msg.role == "assistant":
            langchain_messages.append(AIMessage(content=msg.content))
            
    # Setup initial state
    initial_state = {
        "messages": langchain_messages,
        "form_state": request.form_state,
        "tool_run_history": [],
        "api_key": request.groq_api_key,
        "use_mock": request.use_mock
    }
    
    try:
        # Invoke LangGraph workflow
        result = compiled_agent.invoke(initial_state)
        
        # Get last assistant message
        final_message = result["messages"][-1].content
        updated_form_state = result["form_state"]
        tool_runs = result.get("tool_run_history", [])
        
        return {
            "message": final_message,
            "form_state": updated_form_state,
            "tool_runs": tool_runs
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error executing agent workflow: {str(e)}")

@app.post("/api/interactions")
def create_interaction(interaction: InteractionCreate, db: Session = Depends(get_db)):
    try:
        # Convert lists to comma-separated strings
        products_str = ",".join(interaction.products_discussed)
        materials_str = ",".join(interaction.materials_shared)
        
        db_interaction = Interaction(
            hcp_name=interaction.hcp_name,
            date=interaction.date,
            sentiment=interaction.sentiment,
            products_discussed=products_str,
            summary=interaction.summary,
            materials_shared=materials_str,
            follow_up_date=interaction.follow_up_date,
            next_action=interaction.next_action
        )
        
        db.add(db_interaction)
        db.commit()
        db.refresh(db_interaction)
        
        return {
            "status": "success",
            "id": db_interaction.id,
            "interaction": {
                "id": db_interaction.id,
                "hcp_name": db_interaction.hcp_name,
                "date": db_interaction.date,
                "sentiment": db_interaction.sentiment,
                "products_discussed": interaction.products_discussed,
                "summary": db_interaction.summary,
                "materials_shared": interaction.materials_shared,
                "follow_up_date": db_interaction.follow_up_date,
                "next_action": db_interaction.next_action,
                "created_at": db_interaction.created_at
            }
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

@app.get("/api/interactions")
def get_interactions(db: Session = Depends(get_db)):
    try:
        interactions = db.query(Interaction).order_by(Interaction.created_at.desc()).all()
        result = []
        for i in interactions:
            result.append({
                "id": i.id,
                "hcp_name": i.hcp_name,
                "date": i.date,
                "sentiment": i.sentiment,
                "products_discussed": i.products_discussed.split(",") if i.products_discussed else [],
                "summary": i.summary,
                "materials_shared": i.materials_shared.split(",") if i.materials_shared else [],
                "follow_up_date": i.follow_up_date,
                "next_action": i.next_action,
                "created_at": i.created_at
            })
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/hcps")
def get_hcps(db: Session = Depends(get_db)):
    try:
        hcps = db.query(HCP).all()
        return hcps
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
