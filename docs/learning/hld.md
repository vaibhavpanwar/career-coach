# AI Career Mentor

> A Personal AI Career Operating System

---

# High Level Overview

AI Career Mentor is an AI-powered platform that continuously learns about a software engineer's professional journey and provides personalized career guidance.

Instead of behaving like a chatbot, it acts as a persistent engineering mentor that remembers the user's career over time.

The system combines structured information, documents, external APIs, and AI reasoning to generate meaningful career insights.

---

# Core Idea

Traditional AI answers questions.

AI Career Mentor understands the user.

The application continuously collects information from multiple sources and builds a long-term Career Memory.

Every recommendation is generated using that memory.

---

# High Level Flow

                    User

                      │

        ┌─────────────┼──────────────┐

        │             │              │

    Resume         GitHub        Preferences

        │             │              │

        └─────────────┼──────────────┘

                      │

            Candidate Profile Builder

                      │

               Career Memory Engine

                      │

        ┌─────────────┼──────────────┐

        │             │              │

     Job Search   Mentor+Tools   Retrieval (opt)

        │             │              │

        └─────────────┼──────────────┘

                      │

               Personalized Advice

---

# Main Components

## Candidate Profile

Stores structured user information.

Examples

- Experience
- Skills
- Education
- Salary Expectations
- Preferred Roles
- Preferred Locations

---

## Career Memory

The intelligence layer of the application.

It stores AI-generated understanding of the user's career.

Examples

- Strong Skills
- Weak Skills
- Missing Technologies
- Career Goals
- Growth Areas
- Recommended Roles

Career Memory continuously evolves.

---

## Context sources (not upload-first RAG)

Unstructured / semi-structured context already ingested:

- Resume
- GitHub README
- Saved job descriptions
- (Later optional) certificates, notes

Mentor primarily uses **tools** over services/DB.
Optional embeddings retrieve long text when needed.

---

## Job Intelligence

Collects relevant jobs.

Ranks listings; deep-analyzes on Evaluate.

Generates

- Match Score
- Missing Skills
- Resume Suggestions

---

## AI Mentor

Uses tool calling over

- Career Memory
- Resume / GitHub
- Job data / evaluations
- Optional vector retrieve

to answer career questions.

---

# Data Sources

The system learns from

- Resume
- GitHub
- User Preferences
- Uploaded Documents
- Job Market APIs

Future

- Gmail
- LinkedIn
- LeetCode
- Calendar

---

# AI Pipeline

Data Source

↓

Extraction

↓

Cleaning

↓

Structuring

↓

Career Memory Update

↓

Mentor tools (+ optional embeddings retrieve)

↓

Mentor

---

# Career Memory Pipeline

Resume

+

GitHub

+

User Preferences

↓

LLM Analysis

↓

Structured JSON

↓

Career Memory

↓

Stored in PostgreSQL

---

# Mentor Pipeline (tools first)

User Question

↓

Agent + tool calling

↓

Career Memory / Resume / GitHub / Jobs tools

↓

Optional: retrieve chunks (embeddings)

↓

Personalized Advice

---

# Optional retrieval pipeline (existing sources)

Long text already in DB (resume, README, saved JD)

↓

Chunking

↓

Embeddings

↓

pgvector

↓

retrieve tool → mentor

(Upload-first document vault is not required for v1.)

---

# Job Recommendation Pipeline

Career Memory

+

Job Description

↓

AI Matching (on Evaluate)

↓

Match Score

↓

Missing Skills

↓

Recommendations

---

# Long Term Vision

The application should continuously evolve with the user's career.

Whenever something changes

- New Resume
- New GitHub Project
- New Job
- New Certificate

the mentor becomes smarter.

---

# Future Features

- Interview Coach

- Salary Predictor

- Learning Roadmap

- Resume Optimizer

- Browser Agents

- Automatic Job Applications

- Company Research

- Coding Mentor

- Daily Career Reports

---

# Engineering Goals

This project is primarily built to learn

- Python

- FastAPI

- PostgreSQL

- SQLAlchemy

- Redis

- Celery

- Docker

- OAuth

- Tool Calling / Agents

- Optional pgvector retrieval

- LLM Engineering

while building a production-quality AI backend.

---

# Final Goal

The final product should feel like hiring a senior engineering mentor who has perfect memory of your career.

It should understand the user's past, evaluate the present, and guide future career decisions using AI.