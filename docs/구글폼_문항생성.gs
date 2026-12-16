// 제주 여행 경험 조사 — 구글 폼 문항 자동 생성 (docs/설문지.md 기준)
// 사용법: 구글 폼 편집 화면 ⋮ → Apps Script(또는 script.google.com 새 프로젝트)에 붙여 넣고 setupSurvey 실행
// - 폼에 있던 문항은 모두 지우고 새로 만들어요. (여러 번 실행해도 결과가 같아요)
// - 응답 시트가 연결돼 있지 않으면 새 구글 시트를 만들어 연결해요.
// 폼 주소 docs.google.com/forms/d/<여기>/edit 의 ID
const FORM_ID = '1CEdMVyTyhMfbJa-Pe8RHwP9_LdVYsQoYSYbWD14ySGE';

function setupSurvey() {
  // 폼에서 연 스크립트면 그 폼을, 따로 만든 스크립트면 FORM_ID의 폼을 사용
  const form = FormApp.getActiveForm() || FormApp.openById(FORM_ID);

  // 0. 기존 문항 모두 지우기
  form.getItems().forEach(item => form.deleteItem(item));

  // 1. 폼 기본 설정
  form.setTitle('제주 여행 경험 조사')
    .setDescription(
      '안녕하세요! 제주 여행자에게 도움이 되는 앱을 만들기 위해 여러분의 여행 경험을 여쭙고 있어요.\n' +
      '응답은 앱 기획에만 쓰이고, 이름이나 연락처는 묻지 않아요.\n' +
      '총 11문항 · 약 3분 소요'
    )
    .setCollectEmail(false)
    .setProgressBar(true)
    .setConfirmationMessage('응답해 주셔서 고맙습니다. 폭삭 속았수다! 🌊\n(\'폭삭 속았수다\'는 제주어로 "수고 많으셨습니다"라는 뜻이에요.)');

  // ── Ⅰ. 기본 정보 ──
  form.addSectionHeaderItem().setTitle('Ⅰ. 기본 정보');

  form.addMultipleChoiceItem()
    .setTitle('1. 연령대를 골라 주세요.')
    .setChoiceValues(['10대', '20대', '30대', '40대', '50대', '60대 이상'])
    .setRequired(true);

  form.addMultipleChoiceItem()
    .setTitle('2. 이번 제주 여행은 누구와 함께하나요?')
    .setHelpText('가장 가까운 것 1개를 골라 주세요.')
    .setChoiceValues(['혼자', '친구·연인', '가족 (아이 동반)', '가족 (아이 없이)', '단체·모임'])
    .showOtherOption(true)   // 기타 (직접 입력)
    .setRequired(true);

  form.addMultipleChoiceItem()
    .setTitle('3. 이번 여행에서 가장 많이 이용하는 이동 수단은 무엇인가요?')
    .setHelpText('가장 많이 이용하는 것 1개를 골라 주세요.')
    .setChoiceValues(['렌터카', '자가용 (배로 싣고 온 차 등)', '버스', '택시', '투어 버스·전세 차량', '자전거·도보'])
    .showOtherOption(true)
    .setRequired(true);

  // ── Ⅱ. 여행 경험 ──
  form.addSectionHeaderItem().setTitle('Ⅱ. 여행 경험');

  form.addMultipleChoiceItem()
    .setTitle('4. 제주 여행은 이번이 몇 번째인가요?')
    .setChoiceValues(['처음', '2~3번째', '4번째 이상', '제주에 살고 있어요'])
    .setRequired(true);

  form.addCheckboxItem()
    .setTitle('5. 여행 중 불편했던 점이 있다면 골라 주세요.')
    .setHelpText('최대 3개까지 고를 수 있어요.')
    .setChoiceValues([
      '이동 (렌터카·버스·택시 등)', '날씨 때문에 바뀐 일정', '여행지 정보 찾기',
      '식당 이용 (대기·예약 등)', '숙소 (위치·예약 등)', '비용 (물가·입장료 등)',
      '관광지 혼잡', '특별히 불편한 점은 없었어요'
    ])
    .showOtherOption(true)
    .setValidation(FormApp.createCheckboxValidation()
      .requireSelectAtMost(3)
      .setHelpText('최대 3개까지 고를 수 있어요.')
      .build())
    .setRequired(true);

  // 6번: 답에 따라 7번을 건너뛰기 위해 섹션을 나눠요
  const q6 = form.addMultipleChoiceItem()
    .setTitle('6. 날씨(비·바람·높은 파도 등) 때문에 여행 계획을 바꾼 적이 있나요?')
    .setHelpText('일정을 취소한 경우도 포함해요.')
    .setRequired(true);

  const pageQ7 = form.addPageBreakItem().setTitle('Ⅱ. 여행 경험 (이어서)');
  form.addMultipleChoiceItem()
    .setTitle('7. 계획을 바꿔야 했을 때, 대신 할 거리를 찾는 일은 얼마나 쉬웠나요?')
    .setChoiceValues(['매우 어려웠어요', '어려웠어요', '보통이었어요', '쉬웠어요', '매우 쉬웠어요', '해당 없어요'])
    .setRequired(true);

  const pageRest = form.addPageBreakItem().setTitle('Ⅱ. 여행 경험 (이어서)');

  q6.setChoices([
    q6.createChoice('여러 번 있었어요', pageQ7),
    q6.createChoice('한 번 있었어요', pageQ7),
    q6.createChoice('없었어요', pageRest),       // 7번 건너뛰기
    q6.createChoice('잘 모르겠어요', pageRest)   // 7번 건너뛰기
  ]);

  form.addCheckboxItem()
    .setTitle('8. 여행 정보는 주로 어디서 찾나요?')
    .setHelpText('해당하는 것을 모두 골라 주세요.')
    .setChoiceValues([
      '포털 검색 (네이버·구글 등)', '블로그', 'SNS (인스타그램·유튜브 등)',
      '지도 앱 (네이버지도·카카오맵 등)', '여행 플랫폼 앱 (숙소·투어 예약 앱 등)', '지인 추천'
    ])
    .showOtherOption(true)
    .setRequired(true);

  form.addCheckboxItem()
    .setTitle('9. 제주 바다에서 해 보고 싶은 활동을 모두 골라 주세요.')
    .setChoiceValues([
      '해수욕·물놀이', '스노클링', '체험다이빙·스쿠버다이빙',
      '수상 레저 (서핑·카약·패들보드 등)', '해안 산책', '해안 드라이브',
      '해 보고 싶은 바다 활동은 없어요'
    ])
    .setRequired(true);

  form.addCheckboxItem()
    .setTitle('10. 제주 여행 앱이 있다면 어떤 기능을 쓰고 싶나요?')
    .setHelpText('최대 2개까지 고를 수 있어요.')
    .setChoiceValues([
      '이동 안내 (교통·길찾기)', '현지인 추천 장소', '일정 자동 짜기',
      '날씨에 맞는 장소 추천', '실시간 혼잡도 (관광지·식당 대기 등)', '제주 이야기·문화 해설',
      '특별히 쓰고 싶은 기능은 없어요'
    ])
    .showOtherOption(true)
    .setValidation(FormApp.createCheckboxValidation()
      .requireSelectAtMost(2)
      .setHelpText('최대 2개까지 고를 수 있어요.')
      .build())
    .setRequired(true);

  // ── Ⅲ. 자유 의견 ──
  form.addSectionHeaderItem().setTitle('Ⅲ. 자유 의견');

  form.addParagraphTextItem()
    .setTitle('11. 제주 여행 중 "이런 게 있었으면 좋겠다" 싶었던 순간이 있다면 자유롭게 적어 주세요.')
    .setHelpText('선택 문항이에요. 비워 두고 제출해도 괜찮아요.')
    .setRequired(false);

  // 2. 응답 시트 연결 (이미 연결돼 있으면 그대로 사용)
  let sheetId = null;
  try { sheetId = form.getDestinationId(); } catch (e) { sheetId = null; }
  if (!sheetId) {
    const ss = SpreadsheetApp.create('제주 여행 경험 조사 (응답)');
    form.setDestination(FormApp.DestinationType.SPREADSHEET, ss.getId());
    sheetId = ss.getId();
  }

  Logger.log('문항 수: ' + form.getItems().length);
  Logger.log('응답용 주소: ' + form.getPublishedUrl());
  Logger.log('응답 시트: https://docs.google.com/spreadsheets/d/' + sheetId + '/edit');
}
