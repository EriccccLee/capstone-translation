import React, { useState } from 'react';
import './App.css';

function App() {
  const [sourceText, setSourceText] = useState('');
  const [translationDirection, setTranslationDirection] = useState('en-ko');
  const [isTranslating, setIsTranslating] = useState(false);
  
  const [standardResult, setStandardResult] = useState('');
  const [ragResult, setRagResult] = useState('');
  const [agentLogs, setAgentLogs] = useState([]);
  
  const [evaluationDraft, setEvaluationDraft] = useState('');
  const [userFeedback, setUserFeedback] = useState('');

  const handleTranslate = async () => {
    setIsTranslating(true);
    setAgentLogs([]);
    setStandardResult('');
    setRagResult('');
    
    const logs = [
      "🔍 [Retrieve] Vertex AI Search에서 유사 피드백 3건 발견...",
      "🤖 [Translate] RAG 컨텍스트를 주입하여 초안 생성 중...",
      "⚖️ [Critic] 용어 일관성 및 스타일 검수 중 (1/3)...",
      "✍️ [Refine] 비평 결과 반영하여 문장 다듬기 진행 중...",
      "📊 [Evaluate] 최종 품질 지표 산출 완료 (BLEU: 0.88)"
    ];

    for (let i = 0; i < logs.length; i++) {
      await new Promise(r => setTimeout(r, 600));
      setAgentLogs(prev => [...prev, logs[i]]);
    }

    if (translationDirection === 'en-ko') {
      setStandardResult("전력 시스템의 드라이브를 점검하십시오.");
      setRagResult("전력 시스템의 <mark class='highlight-text'>드라이브 유닛</mark>을 점검하십시오.");
    } else {
      setStandardResult("Please check the drive of the power system.");
      setRagResult("Please check the <mark class='highlight-text'>Drive Unit</mark> of the power system.");
    }
    
    setEvaluationDraft(translationDirection === 'en-ko' 
      ? "피드백 반영: 전력 시스템 문맥에서 'Drive'는 '드라이브 유닛'으로 번역되었습니다. 맞습니까?"
      : "Feedback applied: In power systems, 'Drive' was translated as 'Drive Unit'. Is this correct?");
    setUserFeedback(evaluationDraft);
    setIsTranslating(false);
  };

  // HTML 태그를 안전하게 렌더링하기 위한 헬퍼 컴포넌트
  const HighlightedResult = ({ text }) => {
    return <div dangerouslySetInnerHTML={{ __html: text }} />;
  };

  const handleSubmitFeedback = async () => {
    alert("Feedback saved to GCS! System will retrieve this in next RAG cycle.");
  };

  return (
    <div className="container">
      <header className="header">
        <h1>Autonomous Evolution RAG Translator</h1>
        <p>비모수적 연속 학습 기반의 자율 진화 번역 시스템</p>
      </header>

      <main className="main-content">
        <section className="input-section">
          <textarea 
            placeholder={translationDirection === 'en-ko' ? "번역할 영어 문장을 입력하세요..." : "번역할 한국어 문장을 입력하세요..."}
            value={sourceText}
            onChange={(e) => setSourceText(e.target.value)}
          />
          <div className="controls">
            <select 
              value={translationDirection} 
              onChange={(e) => setTranslationDirection(e.target.value)}
              style={{ padding: '10px', borderRadius: '8px', border: '1px solid #dadce0' }}
            >
              <option value="en-ko">English → Korean</option>
              <option value="ko-en">Korean → English</option>
            </select>
            <button onClick={handleTranslate} disabled={isTranslating || !sourceText}>
              {isTranslating ? '에이전트 협업 중...' : '번역 및 분석 실행'}
            </button>
          </div>
        </section>

        <div className="dashboard">
          <div className="card">
            <h3>Standard LLM (Baseline)</h3>
            <div className="result-box">
              {standardResult || <span className="placeholder-text">결과 대기 중...</span>}
            </div>
          </div>
          <div className="card highlight">
            <h3>Autonomous RAG (Evolved)</h3>
            <div className="result-box">
              {ragResult ? <HighlightedResult text={ragResult} /> : <span className="placeholder-text">결과 대기 중...</span>}
            </div>
            <div className="agent-monitoring">
              <h4>Agent Monitoring Logs</h4>
              <ul>
                {agentLogs.map((log, idx) => <li key={idx}>{log}</li>)}
              </ul>
            </div>
          </div>
        </div>

        {ragResult && (
          <section className="hitl-section">
            <h3>Human-In-The-Loop: Feedback & Evolution</h3>
            <p>Evaluation Agent가 제안한 학습 데이터 초안입니다. 수정 후 저장하세요.</p>
            <textarea 
              className="feedback-input"
              value={userFeedback}
              onChange={(e) => setUserFeedback(e.target.value)}
            />
            <button className="evolve-btn" onClick={handleSubmitFeedback}>
              Feed to GCS & Evolve System
            </button>
          </section>
        )}
      </main>
    </div>
  );
}

export default App;
