import io
import requests
import torch
from fastapi import FastAPI, File, UploadFile, HTTPException, Depends, Form
from fastapi.middleware.cors import CORSMiddleware
from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
import pypdf
import json
import os
from dotenv import load_dotenv # <-- Make sure this is here
load_dotenv()

HUGGING_FACE_TOKEN = os.getenv("HUGGING_FACE_HUB_TOKEN")

# --- Database Setup (SQLAlchemy) ---
from sqlalchemy import create_engine, Column, Integer, String, Text, ForeignKey
from sqlalchemy.orm import sessionmaker, declarative_base, Session, relationship

DATABASE_URL = "sqlite:///./hackathon.db"
Base = declarative_base()

# 1. Candidates Table Model
class Candidate(Base):
    __tablename__ = "candidates"
    id = Column(Integer, primary_key=True, index=True)
    resume_text = Column(Text, nullable=False)
    skills_json = Column(Text) # Storing skills as a JSON string
    matches = relationship("Match", back_populates="candidate")

# 2. Jobs Table Model
class Job(Base):
    __tablename__ = "jobs"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    description = Column(Text, nullable=False)
    matches = relationship("Match", back_populates="job")

# 3. Matches Table Model (Links Candidates and Jobs)
class Match(Base):
    __tablename__ = "matches"
    id = Column(Integer, primary_key=True, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"))
    job_id = Column(Integer, ForeignKey("jobs.id"))
    match_score = Column(Integer)
    matching_skills_json = Column(Text)
    missing_skills_json = Column(Text)
    candidate = relationship("Candidate", back_populates="matches")
    job = relationship("Job", back_populates="matches")

# Create the database and tables
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- Hugging Face Model Configuration ---
model_id = "google/gemma-2b-it"
tokenizer = AutoTokenizer.from_pretrained(model_id, token=HUGGING_FACE_TOKEN) # <-- ADD TOKEN
model = AutoModelForCausalLM.from_pretrained(
    model_id,
    torch_dtype=torch.bfloat16,
    device_map="auto",
    load_in_4bit=True,
    token=HUGGING_FACE_TOKEN # <-- ADD TOKEN
)
pipe = pipeline("text-generation", model=model, tokenizer=tokenizer)
print("✅ Local LLM model loaded successfully!")

# --- FastAPI App Initialization ---
app = FastAPI(title="LLM Job Portal API")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)

# --- FastAPI Startup Event ---
@app.on_event("startup")
def populate_jobs_on_startup():
    """Fetches jobs from the external API and stores them in the database if it's empty."""
    db = SessionLocal()
    if db.query(Job).count() == 0:
        print("Database is empty. Fetching jobs from API source...")
        try:
            response = requests.get("https://jsonplaceholder.typicode.com/posts")
            response.raise_for_status()
            posts = response.json()
            for post in posts[:30]:  # Use the first 30 posts as job listings
                job = Job(title=post['title'], description=post['body'])
                db.add(job)
            db.commit()
            print(f"✅ Successfully populated database with {db.query(Job).count()} jobs.")
        except requests.exceptions.RequestException as e:
            print(f"❌ Failed to fetch jobs: {e}")
    else:
        print("✅ Database already contains jobs.")
    db.close()

# --- Helper Functions ---
def parse_pdf_text(file_contents: bytes) -> str:
    """Extracts plain text from a PDF file's contents."""
    try:
        pdf_reader = pypdf.PdfReader(io.BytesIO(file_contents))
        text = "".join(page.extract_text() or "" for page in pdf_reader.pages)
        if not text:
            raise ValueError("No text could be extracted from the PDF.")
        return text
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to parse PDF: {e}")

def get_llm_response(prompt: str) -> str:
    """Sends a prompt to the local LLM and gets a response."""
    messages = [{"role": "user", "content": prompt}]
    formatted_prompt = pipe.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    outputs = pipe(formatted_prompt, max_new_tokens=300, do_sample=False)
    return outputs[0]["generated_text"][len(formatted_prompt):].strip()

# --- API Endpoints (Minimum 3) ---

# Endpoint 1: The Main Recommendation Logic
@app.post("/api/recommendations")
async def get_job_recommendations(
    db: Session = Depends(get_db),
    resume_file: UploadFile = File(None), # Make file optional
    candidate_id: int = Form(None)        # Add optional candidate_id
):
    """
    Handles two cases:
    1. If candidate_id is provided, retrieves existing candidate and finds matches.
    2. If resume_file is provided, processes new candidate and finds matches.
    """
    if not candidate_id and not resume_file:
        raise HTTPException(status_code=400, detail="Please provide either a resume file or a candidate ID.")

    candidate = None
    if candidate_id:
        # --- PATH 1: Existing Candidate ---
        print(f"Searching for existing candidate with ID: {candidate_id}")
        candidate = db.query(Candidate).filter(Candidate.id == candidate_id).first()
        if not candidate:
            raise HTTPException(status_code=404, detail=f"Candidate with ID {candidate_id} not found.")
        resume_skills = json.loads(candidate.skills_json)
        
    elif resume_file:
        # --- PATH 2: New Candidate ---
        print("Processing new resume file...")
        resume_contents = await resume_file.read()
        resume_text = parse_pdf_text(resume_contents)

        skill_prompt = f"Extract the top 10 skills from this resume. Respond with a JSON list of strings ONLY. Example: [\"Python\", \"SQL\", \"React\"]\n\nResume:\n{resume_text}"
        resume_skills_str = get_llm_response(skill_prompt)
        try:
            resume_skills = json.loads(resume_skills_str)
        except json.JSONDecodeError:
            raise HTTPException(status_code=500, detail="LLM failed to return valid JSON for resume skills.")

        candidate = Candidate(resume_text=resume_text, skills_json=json.dumps(resume_skills))
        db.add(candidate)
        db.commit()
        db.refresh(candidate)

    # --- The Matching Logic (runs for both new and existing candidates) ---
    all_jobs = db.query(Job).all()
    recommendations = []
    
    # Optional: Check if matches for this candidate already exist to save time
    # For a hackathon, re-running the match is fine to show fresh results against new jobs.

    for job in all_jobs:
        match_prompt = f"""
        Analyze the match between the resume skills and the job description.
        Resume Skills: {str(resume_skills)}
        Job Description: {job.title} - {job.description}
        Respond ONLY with a valid JSON object with three keys: "matching_skills", "missing_skills", and "match_score".
        - "match_score": an integer from 0 to 100.
        - "matching_skills": a list of skills the resume has that are relevant to the job.
        - "missing_skills": a list of important skills the job requires that are missing from the resume.
        """
        match_analysis_str = get_llm_response(match_prompt)
        try:
            analysis = json.loads(match_analysis_str)
            recommendations.append({
                "job_title": job.title,
                "match_score": analysis.get("match_score", 0),
                "matching_skills": analysis.get("matching_skills", []),
                "missing_skills": analysis.get("missing_skills", [])
            })
        except (json.JSONDecodeError, TypeError):
            print(f"Warning: LLM returned invalid JSON for job {job.id}. Skipping.")
            continue
            
    sorted_recommendations = sorted(recommendations, key=lambda x: x["match_score"], reverse=True)
    
    # Return the new candidate ID only if it was a new upload
    new_candidate_id = candidate.id if resume_file else None

    return {
        "new_candidate_id": new_candidate_id,
        "recommendations": sorted_recommendations[:5]
    }

# Endpoint 2: List All Jobs
@app.get("/api/jobs")
def list_jobs(db: Session = Depends(get_db)):
    """Returns a list of all jobs from the database."""
    jobs = db.query(Job).all()
    return [{"id": job.id, "title": job.title, "description": job.description} for job in jobs]

# Endpoint 3: Health Check
@app.get("/api/health")
def health_check():
    """Simple health check endpoint."""
    return {"status": "ok", "model_status": "local model loaded"}