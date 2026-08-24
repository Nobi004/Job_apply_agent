module.exports = {
  header: {
    name: "MD. MAHMUDUN NOBI",
    title: "Gen AI Engineer  |  LLM Applications & Agentic Systems",
    location: "Dhaka, Bangladesh",
    phone: "+8801913619685",
    email: "mdmnb435@gmail.com",
    github: "github.com/Nobi004",
    githubLink: "https://github.com/Nobi004",
    linkedin: "linkedin.com/in/nobi004",
    linkedinLink: "https://linkedin.com/in/nobi004",
  },

  summary:
    "Gen AI Engineer with production experience building enterprise-grade LLM applications, agentic systems, and document-intelligence pipelines. Proficient in Python with hands-on expertise in LangChain, LangGraph, RAG architectures, vector databases, and agentic workflows including tool use, function calling, and multi-agent orchestration. Experienced with Azure OpenAI, OpenAI, and Gemini API integration, deploying production APIs with FastAPI, Docker, and Kubernetes, and implementing LLMOps practices including observability (Prometheus/Grafana), evaluation, and guardrails. Delivered production systems attributed with $250K+ in revenue impact. Published IEEE researcher with applied deep learning and fine-tuning experience (LoRA, PEFT).",

  skills: [
    {
      category: "LLM & GenAI Orchestration",
      items: "LangChain, LangGraph, Llama Index, Retrieval-Augmented Generation (RAG), Agentic Workflows, Tool Use, Function Calling, Multi-Agent Orchestration, Prompt Engineering, Model Context Protocol (MCP)",
    },
    {
      category: "LLM Platforms & APIs",
      items: "Azure OpenAI, OpenAI API, Gemini API, Anthropic, AWS Bedrock, Enterprise API Integration",
    },
    {
      category: "LLMOps & Evaluation",
      items: "RAGAS, DeepEval, LangSmith, Observability, Tracing, Guardrails, Cost Governance, Model Safety, Evaluation Frameworks",
    },
    {
      category: "ML / Fine-Tuning",
      items: "PyTorch, TensorFlow, Keras, Scikit-learn, LoRA, QLoRA, PEFT, Model Fine-Tuning, Deep Learning, Open-Source LLMs (Llama, Mistral, Gemma, Qwen)",
    },
    {
      category: "Embeddings & Vector Databases",
      items: "FAISS, ChromaDB, Semantic Search, Vector Retrieval Pipelines, Embeddings",
    },
    {
      category: "Document AI & Multimodal",
      items: "PaddleOCR, OpenCV, Tesseract, LayoutLMv3, Hugging Face Transformers, GraphSAGE, OCR, Structured Data Extraction",
    },
    {
      category: "Backend & Microservices",
      items: "FastAPI, Django, REST APIs, Pydantic, JSON Schema Validation, System Design",
    },
    {
      category: "Cloud & DevOps",
      items: "Docker, Kubernetes (AWS EKS, Azure AKS), CI/CD, GitHub Actions, Prometheus, Grafana, Git, Terraform",
    },
    {
      category: "Languages & Tools",
      items: "Python, Go, SQL, Bash, GitHub Copilot, AI Coding Assistants",
    },
  ],

  experience: [
    {
      role: "Team Lead (Q-Bit Coders) & AI Developer",
      company: "Joint Venture AI, Betopia Group",
      location: "Mohakhali, Dhaka",
      dates: "May 2025 - Apr 2026",
      bullets: [
        "Designed and deployed a production LangGraph-based agentic AI system for natural-language-to-SQL using multi-step reasoning, tool use, function calling, and REST API integration to translate conversational input into validated SQL queries against structured business data.",
        "Architected and shipped a three-stage insurance document-intelligence pipeline for ACORD 25/101 forms: PaddleOCR \u2192 fine-tuned LayoutLMv3 \u2192 Graph Attention Network / GraphSAGE, with JSON schema validation and confidence-based hybrid routing between automation and human review.",
        "Built and launched Voice Mind, a RAG-powered voice assistant integrating OpenAI and Gemini APIs, embeddings, FAISS vector retrieval, Azure TTS, and ElevenLabs for end-to-end voice interaction; reached 1,000+ installs within 7 days.",
        "Led a cross-functional engineering team, conducted code reviews, set technical direction for generative-AI initiatives, and mentored engineers on production LLM system design and LLMOps best practices.",
        "Implemented LLMOps practices including Prometheus/Grafana observability, production monitoring, alerting, and model evaluation pipelines for production LLM workloads.",
        "Authored enterprise-grade technical documentation including a Technical Design Reference and Architecture Blueprint for the AI Policy Validation System (ALPVS).",
        "Collectively, these production systems are attributed with $250K+ in measurable revenue impact.",
      ],
    },
    {
      role: "Data Science for Health Care Intern",
      company: "Bytes of Intelligence",
      location: "Remote, Bangladesh",
      dates: "Mar 2024 - Aug 2024",
      bullets: [
        "Performed data preprocessing, feature engineering, exploratory analysis, and statistical analysis on clinical healthcare datasets.",
        "Built and evaluated machine-learning models using Scikit-learn for healthcare prediction tasks, including model validation, error analysis, and performance optimization.",
        "Applied governance controls and documented discrepancies for escalation, maintaining comprehensive documentation standards.",
      ],
    },
  ],

  projects: [
    {
      name: "AURA \u2014 Agentic AI Runtime",
      org: "Adaptive Intelligence Research Lab",
      bullets: [
        "Solo-architected a Python-based, event-driven agentic AI runtime featuring an async Event Bus, Capability Registry, State Manager with validated lifecycle transitions, and a Governance Gate enforcing allow/deny policy checks on capability access.",
        "Built a Capability Executor pipeline (validate \u2192 governance \u2192 execute) coordinating 3 capability providers; benchmarked at 265k events/sec throughput with 4.4\u03BCs p50 latency.",
        "Validated the runtime with 154 passing unit, integration, and end-to-end tests and 3 controlled research experiments covering capability independence, event reconstruction, and failure isolation.",
        "Shipped AURA v0.1.0 as open source under the Adaptive Intelligence Research Lab.",
      ],
    },
    {
      name: "Driftgate \u2014 LLM Evaluation & Regression-Testing CLI",
      org: null,
      bullets: [
        "Built a zero-dependency, statically compiled Go CLI for automated LLM prompt/response regression testing and evaluation with frozen evaluation sets and evaluation harnesses.",
        "Designed for air-gapped and security-conscious enterprise environments, enabling automated accuracy and consistency checks across model and prompt versions.",
      ],
    },
    {
      name: "ACORD25 Extractor \u2014 Document Intelligence System",
      org: null,
      bullets: [
        "Designed a multi-stage document-understanding pipeline combining OCR and LLM-based structured extraction with schema-constrained generation and validation layers.",
        "Integrated OpenCV, Tesseract, and Hugging Face Transformers for preprocessing and text extraction; implemented prompt engineering and fallback strategies to reduce hallucination.",
      ],
    },
    {
      name: "Voice Mind \u2014 Production RAG Voice Assistant",
      org: null,
      bullets: [
        "Developed a RAG-based conversational AI system with real-time retrieval and contextual response generation using FAISS vector similarity search.",
        "Integrated OpenAI and Gemini APIs with Azure TTS and ElevenLabs for an end-to-end voice interaction loop; achieved 1,000+ users within 7 days of launch.",
      ],
    },
    {
      name: "Adaptive LLM Inference Gateway",
      org: null,
      bullets: [
        "Designed a Qwen2.5-Instruct inference and evaluation workflow on GPU infrastructure with a frozen evaluation set, evaluation harness, and FastAPI backend deployment.",
      ],
    },
    {
      name: "CA-HCTNet \u2014 Guava Ripeness Classification",
      org: null,
      bullets: [
        "Developed a hybrid CNN-Transformer research architecture combining EfficientNetV2-S and ViT-Small with Color-Prior Attention gating for fine-tuned image classification.",
      ],
    },
    {
      name: "AI Policy Validation System (ALPVS)",
      org: null,
      bullets: [
        "Designed and documented an offline AI policy-validation architecture with governance controls, technical design references, and architecture blueprints for engineering and business stakeholders.",
      ],
    },
  ],

  additionalProjects: [
    "Django Study-Content Generation Pipeline \u2014 Parallelized content generation using ThreadPoolExecutor patterns targeting sub-15-second response latency.",
    "Resume Screening Web Application \u2014 NLP-based resume analysis and screening workflow.",
    "Multi-Cancer Image Classification \u2014 Deep-learning experiments across multi-class medical-image datasets.",
    "Brain Tumor Classification \u2014 CNN / VGG16 transfer-learning image classification.",
  ],

  education: {
    degree: "B.Sc. in Electrical & Electronic Engineering (EEE)",
    school: "Faridpur Engineering College, affiliated with University of Dhaka",
    dates: "2020 \u2013 2025",
  },

  publications: [
    {
      citation:
        'Nobi, M.M., Siddique, M.M., et al. "An Interpretable Attention-Guided Hybrid Framework for Power Line Insulator Fault Detection." IEEE / ICEESI 2026.',
      doi: "10.1109/ICEESI68020.2026.11583598",
      doiLink: "https://doi.org/10.1109/ICEESI68020.2026.11583598",
    },
    {
      citation:
        '"WBFVD: A UNet-Based Deep Learning Model for True-to-Color Image Colorization of White-Background Fruits & Vegetables Dataset." IEEE / NCIM 2025.',
      doi: "10.1109/NCIM65934.2025.11160093",
      doiLink: "https://doi.org/10.1109/NCIM65934.2025.11160093",
    },
  ],

  achievements: [
    "Team Lead \u2014 Q-Bit Coders / AI development team; conducted code reviews and drove technical decisions.",
    "Founder / Researcher \u2014 Adaptive Intelligence Research Lab (AIR Lab).",
    "2nd Runner-Up \u2014 AI-Powered Education Management System, SEC EEE FEST 2024.",
    "IEEE Conference Publications \u2014 ICEESI 2026 and NCIM 2025.",
  ],

  targetRoles:
    "Gen AI Engineer | AI Engineer | LLM Engineer | Agentic AI Engineer | AI Systems Engineer | Machine Learning Engineer | Data Science Consultant",
};
