# Capstone Project: Domain-Specific RAG and Demand Forecasting

This directory contains research and planning documents for a capstone project focused on AI-driven data science, specifically exploring Feedback-Loop based Domain-Specific RAG (Retrieval-Augmented Generation) and Demand Forecasting models.

## Project Overview

The project is divided into two primary research areas as evidenced by the documents in this directory:

1.  **Autonomous Evolution Architecture for Domain-Specific RAG**:
    - **Objective**: To overcome the limitations of static RAG systems by implementing a feedback-reinsertion mechanism.
    - **Technology Stack**: Vector Databases, LLMs (e.g., Sonnet 4.0/4.6, Opus 4.6), Multi-agent orchestration (Translate, Critic, Refine agents), and Snowflake/Cortex AI.
    - **Key Concept**: "Non-parametric Continuous Learning" where feedback is dynamically updated in the Context DB to improve performance without direct model weight updates.

2.  **Demand Forecasting based on Shipment Type Clustering**:
    - **Objective**: Classifying product groups (specifically OE_SUM tire products) based on shipment type, seasonality, and quality grades to develop representative demand forecasting models.
    - **Technology Stack**: K-Means Clustering, XGBoost, LightGBM, CatBoost, Rolling Forecast methods.
    - **Key Findings**: Rolling Forecast structures with periodic retraining provide better adaptability to recent data trends and seasonal shifts.

## Key Files

-   **`캡스톤 계획서_AI데이터사이언스학과_이창영(2025729144).pdf`**:
    - Project Proposal/Plan for "Autonomous Evolution Architecture of Domain-Specific RAG based on Feedback Loop."
    - Contains system architecture design, multi-agent workflows, and evaluation metrics (BLEU, ROUGE, COMET, BERTScore).
-   **`출하유형 기반 제품군 분류와 대표 모델 활용 수요예측_Fianl.pdf`**:
    - Final report for the "Demand Forecasting Using Representative Models Based on Shipment Type Clustering" project.
    - Includes detailed analysis of clustering results, feature engineering for time-series forecasting, and model performance comparisons.

## Usage

This directory serves as a documentation repository for the capstone project.
- **Researchers** can refer to the PDFs for the theoretical framework, experimental design, and results.
- **Developers** can use the architectural diagrams and logic described in the plans to implement the feedback-loop RAG or the demand forecasting pipelines.

## Future Research & Implementation
- Integration of external factors (market events, global supply chain issues) into the forecasting models.
- Implementation of the multi-agent RAG system using Snowflake Cortex AI or similar cloud AI environments.
- Automated data pruning logic to maintain high-quality feedback in the RAG system.
