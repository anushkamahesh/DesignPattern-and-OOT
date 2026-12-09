Phase 1 — Skeleton questions
Pattern / focus: Course intro and an empty-but-running three-tier skeleton (no GoF pattern this phase).

Read first: Guide 01 · Requirements

How to answer
Use your own wording. Do not paste textbook definitions or teaching-example class names as if they were your greenhouse types.
When a question asks about this application, refer to what you built (or what the lab required): layers, routes, and tooling.
Short answers are fine when the question is narrow. Write a few sentences when it asks you to explain or compare.
Write each answer inside the matching Your Answer note. Replace the placeholder; leave the question text unchanged.
A. Pattern
In your own words, what is a design pattern? What is it not?
Note

Your Answer

(A design pattern is a named, reusable solution to a design problem that keeps coming up, described by its intent, its structure, and its trade-offs. It is not a finished piece of code you copy and paste, not a library, and not a guarantee of good design. It is a template you adapt to your own classes.)

Name the three GoF pattern families. For each family, give one-sentence: what kind of design problem it addresses. Then place Factory Method and Strategy into the correct family.
Note

Your Answer

Creational: how objects get created, so the code that uses them doesn't depend on concrete classes.
Structural: how classes and objects are composed into larger structures and how they fit together.
Behavioral: how objects communicate and divide responsibility, and how behaviour or algorithms vary.()

A teammate wants to add a pattern “because it is on the course list,” even though the feature is small and unlikely to grow. When should you skip a pattern? What risk do you take if you apply one too early?
Note

Your Answer

(Skip it when the feature is small, stable, and unlikely to vary, because a plain function or class already solves the problem. Applying a pattern too early adds indirection, extra classes, and complexity you don't need, and it can lock in the wrong abstraction before you know how the code will really change. Patterns should answer a pain you actually have, not appear because they are on the course list.)

B. This phase of the application
Why does Phase 1 ship a vertical slice that does almost no greenhouse business logic? What does “empty but running” prove that a folder of unimplemented classes would not?
Note

Your Answer

(A thin slice that touches every tier proves the whole stack works end to end before any business code piles on top. "Empty but running" shows that the backend starts, connects to the database, serves requests, and that the frontend can reach it. A folder of unimplemented classes proves none of that. Wiring problems (config, ports, drivers, CORS) show up early, when they are cheap to fix.)

List the four backend layer packages used in this course (domain, application, infrastructure, interfaces/api). For each, state what belongs there and give one example of something that must not live in domain.
Note

Your Answer

(domain: core business concepts and rules, written as plain Python with no framework dependencies. Example of what must not live here: a SQLAlchemy model or a FastAPI route.
application: use cases and services that orchestrate the domain, plus the interfaces (ports) they need.
infrastructure: technical details such as database access, repositories, migrations, and external clients.
interfaces/api: the HTTP layer: routers, request and response schemas, and dependency wiring.)

What does GET /health return, and why does it check the database instead of only reporting that the HTTP process is up? Why is API documentation served at /scalar, and why is /docs disabled?
Note

Your Answer

(GET /health returns a small JSON status saying the service is healthy. It checks the database because "the process is running" is not the same as "the app can do its job". An API that can't reach its database is effectively down, and a deeper check catches that. Documentation is served at /scalar because the course chose Scalar as the API reference UI, and /docs is disabled so there is one documentation entry point instead of two competing ones.)

Phase 1 requires Alembic (or equivalent) with a baseline migration and no business tables such as devices. Why introduce the migration toolchain before any product schema? What would go wrong if you created tables by hand in Postgres and only added migrations later?
Note

Your Answer

(Setting up Alembic first means the schema is versioned and reproducible from day one, starting with a baseline migration. If you created tables by hand in Postgres and added migrations later, your database would already differ from any history. Teammates and fresh environments couldn't rebuild the same schema, the migrations would have to be reverse-engineered or would clash with existing tables, and you would get drift between machines.)

C. Compare, contrast, and scenarios
Explain dependency direction in this skeleton: which layers may import which? Why must domain code not import FastAPI, SQLAlchemy, or Pydantic models used as HTTP schemas?
Note

Your Answer

(Dependencies point inward. interfaces/api and infrastructure may import application and domain, application may import domain, and domain imports nothing from the outer layers. Domain code must not import FastAPI, SQLAlchemy, or HTTP Pydantic schemas because that ties the core rules to specific frameworks. It would make the domain hard to test without a web server or database, and a framework change would force changes in the business logic.)

The frontend cannot show a healthy badge. A classmate blames “the patterns.” What should you check first (stack, CORS/proxy, health JSON), and why is that a Phase 1 concern rather than a later pattern concern?
Note

Your Answer

(First check the basics, not the patterns. Confirm the backend is actually running and that GET /health returns the expected JSON. Then check that the frontend calls the right URL, and that CORS or the dev proxy allows the request. Finally check that the frontend reads the response fields correctly. This is a Phase 1 concern because it is about wiring the stack together. No pattern exists yet, so the cause has to be configuration, networking, or the contract between the two sides.)

Course completion is at Phase 12, not Phase 1. What is still missing after a successful skeleton, and how do later phases add behaviour without rewriting the foundations you laid here?
Note

Your Answer

(The skeleton has no real greenhouse features: no devices, readings, strategies, or dashboard behaviour. Later phases add these by building on the layers, the migration toolchain, and the health and API setup already in place. New features go in as new domain types, use cases, repositories, and routes, with new migrations for new tables. The foundations stay as they are and are extended rather than rewritten.)
