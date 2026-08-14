# AI Career Mentor

> Your Personal AI Career Operating System

---

# Vision

AI Career Mentor is an intelligent career assistant designed specifically for software engineers and IT professionals.

Instead of being another chatbot, resume checker, or job board, it continuously learns about the user's professional journey and acts as a long-term career mentor.

The platform understands the user from multiple sources such as Resume, GitHub, LinkedIn, Gmail, and Job Market data, then continuously provides personalized career advice.

The goal is to build something that genuinely understands a person's career rather than answering isolated prompts.

---

# Problem Statement

Today's career tools solve only one problem.

Examples:

- Resume builders
- ATS checkers
- Job portals
- LinkedIn
- GitHub
- Interview preparation websites

Every platform knows one small part of the user.

None of them understands the complete picture.

As a result users constantly ask questions like

- Am I ready for AI Engineer roles?
- Which skills should I learn next?
- Why am I not getting interviews?
- Is my salary expectation realistic?
- Which projects should I build?
- Which companies should I target?

There is no system capable of answering these questions using the user's complete career history.

---

# Mission

Build an AI mentor that continuously understands the user's professional growth and helps them make better career decisions.

The mentor should become smarter over time.

Every uploaded document, repository, email, certificate and project should improve the AI's understanding of the user.

---

# Target Users

Initially only focus on:

- Software Engineers
- Backend Developers
- Frontend Developers
- Full Stack Developers
- AI Engineers
- DevOps Engineers
- Mobile Developers

The product is intentionally niche.

Future versions may support every profession.

---

# Goals

The mentor should answer questions like

- Where do I currently stand in the market?
- Which jobs suit me?
- What salary should I expect?
- Which skills are missing?
- How can I improve my resume?
- Which projects should I build?
- Which companies should I target?
- Which certifications are worth doing?
- Am I improving every month?

---

# Non Goals (Version 1)

The first version will NOT include

- Auto applying for jobs
- Interview scheduling
- LinkedIn automation
- Naukri automation
- Cover letter generation
- Browser agents
- Mobile application

The focus is building the intelligence layer first.

---

# Core Philosophy

The product should NOT feel like ChatGPT.

Instead it should feel like

"I have hired an experienced engineering mentor who remembers everything about my career."

Memory is the biggest differentiator.

---

# Product Overview

The application consists of five major components.

1. Candidate Profile

Stores structured information.

Examples

- Name
- Experience
- Skills
- Education
- Preferred Roles
- Salary Expectations
- Preferred Location

---

2. Career Memory

This is the brain of the application.

It stores everything the AI learns.

Examples

- Strong skills
- Weak skills
- Career goals
- Frequently used technologies
- Favorite domains
- Leadership experience
- Architecture experience
- Communication quality

The memory continuously evolves.

---

3. Knowledge / context sources

Primary context is **already in the product**, not a separate upload-first vault:

- Resume (text + intelligence)
- GitHub (repos, READMEs, languages, commits)
- Career Memory (structured)
- Profile preferences
- Saved / evaluated jobs + descriptions

Long text may later be embedded for similarity search (retrieve tool).
Optional user uploads (certificates, notes) are a thin add-on — not required for v1 Q&A.

---

4. Job Intelligence

Collects jobs from APIs.

Ranks listings cheaply (e.g. skill overlap).

On Evaluate, generates

- Match Score
- Missing Skills
- Suggested Resume Improvements
- Rationale / summary

---

5. AI Mentor

The conversational assistant.

Unlike a normal chatbot, every response is grounded via **tools** over

- Career Memory
- Resume
- GitHub
- Jobs / evaluations
- Optional retrieved chunks of long text

The mentor never answers in isolation.

---

# User Journey

Step 1

Create account.

---

Step 2

Upload resume.

---

Step 3

Connect GitHub.

---

Step 4

Answer onboarding questions.

Examples

- Experience
- Salary
- Preferred roles
- Preferred location
- Remote preference

---

Step 5

AI builds Career Memory.

---

Step 6

System fetches matching jobs.

---

Step 7

User asks questions naturally.

Example

"What should I learn next?"

The mentor already knows everything.

---

# AI Responsibilities

The AI should

- Analyze resumes
- Understand GitHub projects
- Learn career goals
- Remember previous conversations
- Suggest improvements
- Match jobs
- Explain reasoning
- Detect missing skills
- Recommend learning resources

The AI should never hallucinate.

Every recommendation should include reasoning.

---

# Career Memory

Career Memory is NOT conversation history.

It is a structured understanding of the user.

Example

Skills

- React
- FastAPI
- PostgreSQL

Strengths

- Frontend Architecture
- Microservices

Weaknesses

- AWS
- Kubernetes

Goals

Become AI Backend Engineer

Salary

30 LPA

Preferred Domains

- AI
- SaaS
- Developer Tools

This memory updates whenever new information is discovered.

---

# Example Questions

The mentor should answer

"What salary should I expect?"

"What projects should I build?"

"Am I ready for FAANG?"

"Why am I getting rejected?"

"How does my GitHub compare to others?"

"What should I learn this month?"

"What are my strongest skills?"

"Which companies should I target?"

"How should I rewrite my resume?"

---

# Success Criteria

A successful product should

Understand the user deeply.

Provide actionable career advice.

Remember previous knowledge.

Become smarter over time.

Require minimal manual input.

Feel like talking to a senior engineering mentor.

---

# Future Vision

Future versions may include

- Browser agents
- Automatic job applications
- Interview simulator
- Coding mentor
- Daily career reports
- Salary prediction
- Learning roadmap generation
- LinkedIn content suggestions
- Mock interviews
- Company research
- Personalized learning plans
- AI Recruiter Mode

---

# Guiding Principle

The application should never become another chatbot.

It should become a long-term career companion that grows together with the user.

If ChatGPT answers questions,

AI Career Mentor understands people.
