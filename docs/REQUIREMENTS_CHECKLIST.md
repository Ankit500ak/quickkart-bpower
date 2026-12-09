# B-Power Industries — Exhaustive Requirements Checklist

**Source:** Assignment brief `test1 (1).pdf` — "Technical Assessment: AI-Powered
Quick-Commerce Aggregator & Multi-Vendor Platform" (7 pages, read in full).
Every item below is traceable to the brief via its *brief says* anchor. Items the
brief only implies are marked **[implied]**. Nothing here is invented; where a
detail comes from the assignment email / submission pack rather than the PDF,
that is stated.

**Assessment structure (brief §2):** Task 1 Price comparison **35/100** ·
Task 2 Multi-vendor e-commerce **30/100** · Task 3 Backend and database
**15/100** · Task 4 AI tools and GitHub **10/100** · Task 5 Technical
explanation **10/100** = **100 marks**.
**Phase 1 time limit:** 3–4 days *(brief: "Phase 1: The Take-Home Assignment
(Time limit: 3-4 Days)")*.

---

## 0. Overall objective — what the candidate must demonstrate

- [ ] Build a price comparison platform for products listed on Blinkit, Zepto and other quick-commerce platforms — *brief says: §1 ability 1, "Build a price comparison platform for products listed on Blinkit, Zepto and other quick-commerce platforms"*
- [ ] Extract product names, prices, discounts, images and availability using permitted data sources — *brief says: §1 ability 2, "Extract product names, prices, discounts, images and availability using permitted data sources"*
- [ ] Build a multi-vendor e-commerce website — *brief says: §1 ability 3*
- [ ] Develop backend APIs, database architecture and frontend interfaces — *brief says: §1 ability 4*
- [ ] Use AI coding agents to accelerate development — *brief says: §1 ability 5, "Use AI coding agents to accelerate development"*
- [ ] Work with GitHub and deliver production-oriented code — *brief says: §1 ability 6*
- [ ] Be able to eventually develop both web and mobile applications — *brief says: §1 ability 7, "Eventually develop both web and mobile applications"*
- [ ] Architect a multi-vendor e-commerce system — *brief says: Objective, "Evaluate the candidate's ability to architect a multi-vendor e-commerce system"*
- [ ] Address the complex anti-bot scraping mechanisms of quick-commerce apps (specifically Blinkit and Zepto) — *brief says: Objective, "bypass complex anti-bot scraping mechanisms (specifically for quick-commerce apps like Blinkit and Zepto)" — note the tension with §1's "permitted data sources"; the approach must be explained, not hidden*
- [ ] Build cross-platform applications — *brief says: Objective, "build cross-platform applications"*
- [ ] Integrate AI to create a superior user experience — *brief says: Objective, "integrate AI to create a superior user experience"*
- [ ] Demonstrate actual development ability, not just an AI-generated UI — *brief says: §1 Important, "We are testing actual development ability, not just the ability to generate a UI using AI"*
- [ ] Be able to explain the code, database design, APIs and data extraction methods — *brief says: §1 Important, "Candidates must explain their code, database design, APIs and data extraction methods"*

## Task 1 — Blinkit / Zepto price comparison platform (35 marks)

### 1A. Comparison website — required features

- [ ] Search products by name — *brief says: Task 1 Required features, "Search products by name"*
- [ ] Display the product name — *brief says: Task 1 Required features, "Display product name and image"*
- [ ] Display the product image — *brief says: Task 1 Required features, "Display product name and image"*
- [ ] Show prices from different platforms (Blinkit, Zepto and other platforms) — *brief says: Task 1 Required features, "Show prices from different platforms"; assignment text, "compare its prices across Blinkit, Zepto and other platforms"*
- [ ] Show discount where available — *brief says: Task 1 Required features, "Show discount and availability where available"*
- [ ] Show availability where available — *brief says: Task 1 Required features, "Show discount and availability where available"*
- [ ] Highlight the lowest available price (lowest among in-stock offers) — *brief says: Task 1 Required features, "Highlight the lowest available price"*
- [ ] Show the platform name against each price — *brief says: Task 1 Required features, "Show platform name and last-updated timestamp"*
- [ ] Show a last-updated timestamp for the price data — *brief says: Task 1 Required features, "Show platform name and last-updated timestamp"*
- [ ] Filter by price — *brief says: Task 1 Required features, "Filter and sort by price"*
- [ ] Sort by price — *brief says: Task 1 Required features, "Filter and sort by price"*
- [ ] The site is a working website where users search for a grocery product — *brief says: Task 1 Assignment, "Create a basic website where users can search for a grocery product"*

### 1B. Sample test data (must reproduce these products/prices)

- [ ] Amul Milk 500ml — Blinkit ₹34 / Zepto ₹32 — *brief says: Task 1 Sample test data table*
- [ ] Tata Salt 1kg — Blinkit ₹28 / Zepto ₹26 — *brief says: Task 1 Sample test data table*
- [ ] Aashirvaad Atta 5kg — Blinkit ₹265 / Zepto ₹259 — *brief says: Task 1 Sample test data table*
- [ ] Fortune Oil 1L — Blinkit ₹145 / Zepto ₹149 — *brief says: Task 1 Sample test data table*
- [ ] Maggi 70g — Blinkit ₹14 / Zepto ₹15 — *brief says: Task 1 Sample test data table*

### 1C. Real-data integration approach

- [ ] Mock data may be used initially — *brief says: Task 1, "The candidate can use mock data initially"*
- [ ] A technically sound approach to integrating real product data is demonstrated (not just mock data) — *brief says: Task 1, "but must demonstrate a technically sound approach to integrating real product data"*

### 1D. Data extraction challenge — expected knowledge (explain AND demonstrate)

- [ ] Explain and demonstrate how data would be collected from Blinkit and Zepto — *brief says: Task 1 Data extraction challenge, "Explain and demonstrate how you would collect data from Blinkit and Zepto"*
- [ ] Python `requests` and APIs used / understood — *brief says: Expected knowledge, "Python requests and APIs"*
- [ ] HTML parsing using BeautifulSoup — *brief says: Expected knowledge, "HTML parsing using BeautifulSoup"*
- [ ] Playwright or Selenium used where browser automation is permitted — *brief says: Expected knowledge, "Playwright or Selenium where browser automation is permitted"*
- [ ] JSON parsing and API response analysis — *brief says: Expected knowledge, "JSON parsing and API response analysis"*
- [ ] Handling of pagination — *brief says: Expected knowledge, "Handling pagination, rate limits and errors"*
- [ ] Handling of rate limits — *brief says: Expected knowledge, "Handling pagination, rate limits and errors"*
- [ ] Handling of errors in the pipeline — *brief says: Expected knowledge, "Handling pagination, rate limits and errors"*
- [ ] Scheduled data refresh — *brief says: Expected knowledge, "Scheduled data refresh"*
- [ ] Product matching across platforms (same product on Blinkit vs Zepto recognised as one product) — *brief says: Expected knowledge, "Product matching across platforms"*

### 1E. Task 1 context the solution must respect

- [ ] The approach accounts for heavy anti-bot protections — Cloudflare, dynamic rendering, CAPTCHAs — on Blinkit/Zepto — *brief says: Task 1 Context, "Blinkit and Zepto use heavy anti-bot protections (Cloudflare, dynamic rendering, CAPTCHAs)"*
- [ ] Prices/inventory change by the minute, so data freshness is handled/shown — *brief says: Task 1 Context, "their inventory/prices change by the minute"* **[implied: freshness/refresh design + the 1A timestamp]**
- [ ] Delivery times are treated as part of the "price" in quick commerce — *brief says: Task 1 Context, "delivery times are a crucial part of the 'price' in quick commerce"* **[implied: surface delivery time/ETA alongside price, or explicitly address it in the explanation]**

## Task 2 — Multi-vendor e-commerce website (30 marks)

### 2A. User types

- [ ] Customer user type exists — *brief says: Task 2, "Build a basic marketplace with three types of users: 1. Customer"*
- [ ] Seller / Vendor user type exists — *brief says: Task 2, "2. Seller / Vendor"*
- [ ] Administrator user type exists — *brief says: Task 2, "3. Administrator"*

### 2B. Customer functionality

- [ ] Product listing — *brief says: Task 2 Customer functionality, "Product listing and product details"*
- [ ] Product details page/view — *brief says: Task 2 Customer functionality, "Product listing and product details"*
- [ ] Search — *brief says: Task 2 Customer functionality, "Search and category filters"*
- [ ] Category filters — *brief says: Task 2 Customer functionality, "Search and category filters"*
- [ ] Add to cart — *brief says: Task 2 Customer functionality, "Add to cart"*
- [ ] Checkout interface — *brief says: Task 2 Customer functionality, "Checkout interface"*
- [ ] Order history — *brief says: Task 2 Customer functionality, "Order history"*

### 2C. Vendor functionality

- [ ] Vendor registration — *brief says: Task 2 Vendor functionality, "Vendor registration"*
- [ ] Add products — *brief says: Task 2 Vendor functionality, "Add, edit and delete products"*
- [ ] Edit products — *brief says: Task 2 Vendor functionality, "Add, edit and delete products"*
- [ ] Delete products — *brief says: Task 2 Vendor functionality, "Add, edit and delete products"*
- [ ] Set product price — *brief says: Task 2 Vendor functionality, "Set product price and inventory"*
- [ ] Set inventory — *brief says: Task 2 Vendor functionality, "Set product price and inventory"*
- [ ] View customer orders (for their products) — *brief says: Task 2 Vendor functionality, "View customer orders"*
- [ ] Update order status — *brief says: Task 2 Vendor functionality, "Update order status"*

### 2D. Admin functionality

- [ ] View all vendors — *brief says: Task 2 Admin functionality, "View all vendors"*
- [ ] Approve vendor registration — *brief says: Task 2 Admin functionality, "Approve or reject vendor registration"*
- [ ] Reject vendor registration — *brief says: Task 2 Admin functionality, "Approve or reject vendor registration"*
- [ ] Manage products — *brief says: Task 2 Admin functionality, "Manage products and categories"*
- [ ] Manage categories — *brief says: Task 2 Admin functionality, "Manage products and categories"*
- [ ] View all orders — *brief says: Task 2 Admin functionality, "View all orders"*

### 2E. Bonus

- [ ] Vendor-wise order splitting demonstrated (one checkout → per-vendor sub-orders) — *brief says: Task 2 Bonus, "Demonstrate how you would implement vendor-wise order splitting"*
- [ ] Commission calculation demonstrated — *brief says: Task 2 Bonus, "commission calculation"*
- [ ] Payment settlement demonstrated — *brief says: Task 2 Bonus, "and payment settlement"*

### 2F. Deliverable minimums

- [ ] A working basic marketplace is delivered (runs, not just screens/code) — *brief says: Task 2 Deliverable, "A working basic marketplace"*
- [ ] At least **two vendors** in the demo data — *brief says: Task 2 Deliverable, "with at least two vendors"*
- [ ] At least **five products** in the demo data — *brief says: Task 2 Deliverable, "and five products"*

## Task 3 — Backend and database architecture (15 marks)

### 3A. Architecture deliverable

- [ ] A basic database architecture is created or explained — *brief says: Task 3, "Candidate must create or explain a basic database architecture"*

### 3B. Expected entities (all 11 must exist)

- [ ] Users — *brief says: Task 3 Expected entities*
- [ ] Vendors — *brief says: Task 3 Expected entities*
- [ ] Products — *brief says: Task 3 Expected entities*
- [ ] Categories — *brief says: Task 3 Expected entities*
- [ ] Inventory — *brief says: Task 3 Expected entities*
- [ ] Orders — *brief says: Task 3 Expected entities*
- [ ] Order_Items — *brief says: Task 3 Expected entities*
- [ ] Payments — *brief says: Task 3 Expected entities*
- [ ] Commissions — *brief says: Task 3 Expected entities*
- [ ] Product_Prices — *brief says: Task 3 Expected entities*
- [ ] Platforms — *brief says: Task 3 Expected entities*

### 3C. Technical requirements

- [ ] REST API development — *brief says: Task 3 Technical requirements, "REST API development"*
- [ ] CRUD operations — *brief says: Task 3 Technical requirements, "CRUD operations"*
- [ ] Database relationships (FKs / joins between the entities) — *brief says: Task 3 Technical requirements, "Database relationships"*
- [ ] Authentication — *brief says: Task 3 Technical requirements, "Authentication and role-based access"*
- [ ] Role-based access (Customer / Vendor / Admin enforced) — *brief says: Task 3 Technical requirements, "Authentication and role-based access"*
- [ ] Input validation — *brief says: Task 3 Technical requirements, "Input validation"*
- [ ] Basic error handling — *brief says: Task 3 Technical requirements, "Basic error handling"*

### 3D. Preferred technologies (brief's own stack table)

- [ ] Frontend: React / Next.js — *brief says: Task 3 Preferred technologies table*
- [ ] Backend: Python FastAPI / Django — *brief says: Task 3 Preferred technologies table*
- [ ] Database: PostgreSQL / Supabase — *brief says: Task 3 Preferred technologies table*
- [ ] Automation: Playwright — *brief says: Task 3 Preferred technologies table*
- [ ] AI tooling: ChatGPT / Claude / Cursor — *brief says: Task 3 Preferred technologies table*
- [ ] Version control: GitHub — *brief says: Task 3 Preferred technologies table*

## Task 4 — AI-powered development and GitHub (10 marks)

- [ ] Use of an AI coding agent is demonstrated — *brief says: Task 4, "Use of an AI coding agent"*
- [ ] Ability to generate code using AI — *brief says: Task 4, "Ability to generate and modify code using AI"*
- [ ] Ability to modify AI-generated code — *brief says: Task 4, "Ability to generate and modify code using AI"*
- [ ] Debugging of AI-generated code — *brief says: Task 4, "Debugging AI-generated code"*
- [ ] A GitHub repository is created for the project — *brief says: Task 4, "Creating a GitHub repository"*
- [ ] Meaningful commits (small, descriptive, incremental — not one dump) — *brief says: Task 4, "Meaningful commits"*
- [ ] README documentation — *brief says: Task 4, "README documentation"*
- [ ] Environment variable management (e.g. `.env` + `.env.example`, no secrets committed) — *brief says: Task 4, "Environment variable management"*
- [ ] Basic deployment knowledge demonstrated — *brief says: Task 4, "Basic deployment knowledge"*
- [ ] Candidate understands and can explain every important component (AI-generated code is allowed, understanding is mandatory) — *brief says: Task 4 Important, "AI-generated code is allowed. However, the candidate must understand and explain every important component"*

## Task 5 — Technical explanation (10 marks)

- [ ] Candidate is prepared for a live technical explanation of the project — *brief says: §2 allocation, "Task 5 – Technical explanation, 10/100, 10 minutes"*
- [ ] Can explain the code — *brief says: §1 Important, "Candidates must explain their code…"*
- [ ] Can explain the database design — *brief says: §1 Important, "…database design…"*
- [ ] Can explain the APIs — *brief says: §1 Important, "…APIs…"*
- [ ] Can explain the data extraction methods — *brief says: §1 Important, "…and data extraction methods"*

---

## Submission mechanics

- **Deadline: 13 December 2026** (per the assignment email / task instruction;
  the brief PDF itself sets the Phase 1 time limit at **3–4 days**).
- **How:** Google Form — https://forms.gle/XHEBKJoaSbwHq2X77 (from the
  assignment email; the PDF contains no submission link or form).
- **Hand over:** the GitHub repository link (`github.com/Ankit500ak/quickkart-bpower`,
  public) and the live-demo access — per `SUBMISSION.md`, no public deployment
  exists, so the form/repo must carry the run instructions instead:
  `docker compose up --build` → web http://localhost:3000, API
  http://localhost:8000/docs, with seeded demo accounts for all three roles
  (admin / customer / two approved vendors + one pending vendor, shared demo
  password `demo1234`).
- **Evaluation walkthrough time budgeted by the brief (§2):** Task 1 — 45 min ·
  Task 2 — 40 min · Task 3 — 15 min · Task 4 — 10 min · Task 5 — 10 min. The
  demo must be walkable role-by-role inside these windows.
- **Hiring contact:** Gaurav Bajaj, connect@bpower.in (per assignment email /
  `SUBMISSION.md`).
- **Status at checklist creation (9 Dec 2026):** form NOT yet submitted; the
  GitHub repo does not yet exist (creation blocked via connector — Ankit to
  create the empty public repo, then push). See `SUBMISSION.md`.

## Notes / known tensions in the brief itself

- The Objective says "bypass complex anti-bot scraping mechanisms" while §1
  ability 2 restricts extraction to "permitted data sources" and Task 1 says
  browser automation "where permitted". The checklist therefore requires the
  anti-bot reality to be **addressed and explained** (§0, §1E), with the
  live-vs-snapshot boundary stated honestly — not actual circumvention.
- The brief PDF contains no separate Task 5 section body and no submission
  instructions; Task 5's content is defined by the §2 allocation table and the
  two "Important" notes (§1 and Task 4), which is what §Task 5 above traces to.
