import os
import re
import pandas as pd
from dotenv import load_dotenv
from huggingface_hub import login
from datasets import load_dataset

# 1. Hugging Face 로그인
load_dotenv()
token = os.getenv("hugging_face_token")
if token:
    login(token=token, add_to_git_credential=True)
    print("Hugging Face 로그인 성공!")
else:
    print("토큰을 찾을 수 없습니다. .env 파일을 확인해주세요.")

# 2. 데이터셋 로드
ds = load_dataset("supergoose/flan_combined_task787_pawsx_korean_chinese_translation")

def extract_qa_pairs(input_text, target_text):
    """
    다양한 FLAN 프롬프트 형식([Q]/[A], Q/A, Example/Output 등)에서 
    한국어(Q)와 중국어(A) 텍스트 쌍을 추출합니다.
    """
    pairs = []
    
    # 1. [Q]: [A]: 형식 (전체 쌍 추출)
    q_matches = re.findall(r'\[Q\]:\s*(.*?)\n\[A\]:\s*(.*?)(?=\n\n\n|\[Q\]:|$)', input_text, re.DOTALL)
    for q, a in q_matches:
        if q.strip() and a.strip():
            pairs.append({"Korean": q.strip(), "Chinese": a.strip()})
            
    # 2. Q: A: 형식 (전체 쌍 추출)
    q_matches = re.findall(r'Q:\s*(.*?)\n\nA:\s*(.*?)(?=\n\n\n|\*\*\*\*|Q:|$)', input_text, re.DOTALL)
    for q, a in q_matches:
        if q.strip() and a.strip():
            pairs.append({"Korean": q.strip(), "Chinese": a.strip()})

    # 3. Ex Input: Ex Output: 형식 (전체 쌍 추출)
    q_matches = re.findall(r'Ex Input:\n(.*?)\n\nEx Output:\n(.*?)(?=\n\n|Ex Input:|$)', input_text, re.DOTALL)
    for q, a in q_matches:
        if q.strip() and a.strip():
            pairs.append({"Korean": q.strip(), "Chinese": a.strip()})

    # 4. Example: Output: 형식 (전체 쌍 추출)
    q_matches = re.findall(r'Example:\s*(.*?)\nOutput:\s*(.*?)(?=\n\n|New input case|$)', input_text, re.DOTALL)
    for q, a in q_matches:
        if q.strip() and a.strip():
            pairs.append({"Korean": q.strip(), "Chinese": a.strip()})

    # 5. 최종 문제(답변이 없는 마지막 Q)와 target_text 매칭
    final_query = None
    input_stripped = input_text.strip()
    
    if "New input case for you:" in input_text:
        match = re.search(r'New input case for you:\s*(.*?)\nOutput:', input_text, re.DOTALL)
        if match: final_query = match.group(1).strip()
    elif re.search(r'\[A\]:\s*$', input_stripped):
        match = re.findall(r'\[Q\]:\s*(.*?)\n\[A\]:\s*$', input_stripped, re.DOTALL)
        if match: final_query = match[-1].strip()
    elif re.search(r'A:\s*$', input_stripped):
        match = re.findall(r'Q:\s*(.*?)\n\nA:\s*$', input_stripped, re.DOTALL)
        if match: final_query = match[-1].strip()
    elif re.search(r'Ex Output:\s*$', input_stripped):
        match = re.findall(r'Ex Input:\n(.*?)\n\nEx Output:\s*$', input_stripped, re.DOTALL)
        if match: final_query = match[-1].strip()

    if final_query:
        pairs.append({"Korean": final_query, "Chinese": target_text.strip()})
        
    return pairs

# 3. 데이터 추출 (테스트를 위해 상위 100개만)
all_extracted = []
print("데이터 추출 중...")

# zip을 사용하여 리스트의 각 항목을 하나씩 순회해야 합니다.
for input_str, target_str in zip(ds['train']['inputs'][:100], ds['train']['targets'][:100]):
    all_extracted.extend(extract_qa_pairs(input_str, target_str))

# 4. 데이터프레임 생성
df = pd.DataFrame(all_extracted)
df
df.to_excel('dataset.xlsx',index=False)
