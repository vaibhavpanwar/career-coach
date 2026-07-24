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

     Job Search      RAG         AI Mentor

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

## Knowledge Base

Stores unstructured information.

Examples

- Resume
- GitHub README
- Certificates
- PDFs
- Notes
- Job Descriptions

This data is searchable using RAG.

---

## Job Intelligence

Collects relevant jobs.

Analyzes every job.

Generates

- Match Score
- Missing Skills
- Resume Suggestions

---

## AI Mentor

Uses

- Career Memory
- Knowledge Base
- Current Market
- Job Data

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

Embeddings

↓

Knowledge Base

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

# RAG Pipeline

Document

↓

Chunking

↓

Embeddings

↓

Vector Database

↓

Retriever

↓

Context

↓

LLM

---

# Job Recommendation Pipeline

Career Memory

+

Job Description

↓

AI Matching

↓

Match Score

↓

Missing Skills

↓

Recommendations

---

# Mentor Pipeline

User Question

↓

Career Memory

↓

Relevant Documents

↓

Relevant Jobs

↓

LLM

↓

Personalized Advice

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

- RAG

- Vector Databases

- AI Agents

- Tool Calling

- LLM Engineering

while building a production-quality AI backend.

---

# Final Goal

The final product should feel like hiring a senior engineering mentor who has perfect memory of your career.

It should understand the user's past, evaluate the present, and guide future career decisions using AI.