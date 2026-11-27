Supabase 연동 버전
Render Python Web Service:
Build: pip install -r requirements.txt
Start: gunicorn server:app
환경변수: SUPABASE_URL, SUPABASE_KEY (서버 전용 secret 또는 legacy service_role), ADMIN_PASSWORD (강력한 비밀번호)
비밀 키는 GitHub에 올리지 마세요.
SQL로 posts, intros 테이블과 비공개 photos 버킷을 먼저 생성합니다.
공개 웹사이트에서는 링크를 아는 누구나 글 및 사진을 읽고 올릴 수 있습니다. 민감한 개인정보나 동의 없는 사진은 게시하지 마세요. 공개 운영 전 업로드 제한 및 접근 제어를 추가하는 것이 좋습니다.
