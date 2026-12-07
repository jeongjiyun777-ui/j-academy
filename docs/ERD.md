# J-academy 데이터베이스 ERD

저장소의 `db/schema.sql`, `db/refresh_tokens.sql` 기준입니다. 운영 DB를 실시간 조회한 그림은 아닙니다. 전체 8개 테이블의 컬럼과 실제 FK 관계를 표시했습니다.

- PK: 행을 구별하는 기본키
- FK: 다른 테이블을 참조하는 외래키
- UK: 중복을 허용하지 않는 값
- `||--o{`: 부모 한 행에 자식이 0개 이상 연결됨
- `|o--o{`: 자식의 부모 참조가 선택 사항임

## 전체 ERD

```mermaid
erDiagram
    students ||--o{ applications : applies
    students ||--o{ chat_history : asks
    students ||--o{ orders : places
    courses ||--o{ orders : ordered_course
    students |o--o{ refresh_tokens : student_session
    managers |o--o{ refresh_tokens : manager_session

    students {
        bigint id PK
        varchar name
        varchar username UK
        text password_hash
        date birth_date
        varchar phone UK
        integer age
        text memo
        timestamptz created_at
        timestamptz updated_at
    }
    managers {
        integer id PK
        varchar name
        varchar username UK
        text password_hash
        integer age
        varchar status
        text memo
        timestamptz created_at
        timestamptz updated_at
    }
    applications {
        bigint id PK
        bigint student_id FK
        varchar subject
        varchar class_name
        varchar status
        timestamptz created_at
        timestamptz updated_at
    }
    chat_history {
        bigint id PK
        bigint student_id FK
        varchar subject
        varchar class_name
        text question
        text answer
        timestamp created_at
        timestamp updated_at
    }
    inquiries {
        integer id PK
        varchar inquiry_type
        varchar name
        varchar phone
        varchar title
        text content
        varchar status
        timestamptz created_at
    }
    courses {
        bigint id PK
        varchar subject
        varchar level
        integer price_krw
    }
    orders {
        bigint id PK
        bigint student_id FK
        bigint course_id FK
        integer amount_krw
        varchar toss_order_id UK
        varchar toss_payment_key UK
        timestamptz paid_at
        varchar status
        timestamptz created_at
    }
    refresh_tokens {
        bigint id PK
        varchar token_hash UK
        integer manager_id FK
        bigint student_id FK
        timestamptz expires_at
        timestamptz created_at
    }
```

## 관계와 설계 이유

| 관계 | 본질 |
| --- | --- |
| 학생 → 수강 신청 | 학생 한 명이 여러 과목·반을 신청할 수 있습니다. |
| 학생 → 채팅 기록 | 학생별 질문·답변을 여러 건 보관합니다. |
| 학생·강좌 → 주문 | 누가 어떤 강좌를 주문했는지 연결합니다. 주문 당시 금액은 `amount_krw`에 따로 보관합니다. |
| 학생·관리자 → 리프레시 토큰 | 계정별 로그인 갱신 기록입니다. 토큰 하나는 CHECK 제약에 따라 학생 또는 관리자 중 정확히 한 계정에만 연결됩니다. |
| 문의 | 회원 FK 없이 이름·연락처로 접수하므로 독립 테이블로 표시합니다. |

## 중복과 상태 규칙

- 수강 신청: `UNIQUE(student_id, subject, class_name)`. 영어 A반과 B반은 함께 신청할 수 있지만 같은 학생의 영어 A반은 중복 저장할 수 없습니다.
- 강좌: `UNIQUE(subject, level)`. 동일 과목·단계의 강좌를 중복 등록하지 않습니다.
- 주문: 토스 주문번호와 결제키에 각각 UNIQUE 인덱스가 있습니다. 결제키는 결제 전 NULL일 수 있습니다.
- 주문 상태: 결제대기는 결제키·결제시각이 NULL이고, 결제완료는 두 값이 모두 있어야 합니다.
- 학생 삭제: 수강 신청·채팅·학생 리프레시 토큰은 CASCADE 삭제됩니다. 주문의 학생 FK에는 CASCADE가 없어 주문이 있는 학생의 삭제가 제한됩니다.
- 과목·반 이름이 같다는 이유로 신청·채팅·강좌 사이에 선을 추가하지 않았습니다. 현재 해당 컬럼 사이에는 FK가 없습니다.
- 결제 정보는 현재 `orders` 안에 저장합니다. 별도 `payments` 테이블은 아직 없습니다.

## 원본 SQL

- [기본 테이블·강좌·주문](../db/schema.sql)
- [리프레시 토큰](../db/refresh_tokens.sql)
- [기존 DB의 신청 중복 기준 변경](../db/application_classes.sql)

GitHub에서 이 파일을 열면 Mermaid 다이어그램을 볼 수 있습니다. 스키마를 변경할 때 이 문서도 함께 갱신합니다.
