/-!
# 第222回国会 閣法第1号 第3章（就業者負担軽減支援金）の形式化

条文の読みはこのファイルの定義に固定してある。Lean が保証するのは
「この定義のもとで定理が成り立つ」ことだけで、定義が条文に忠実かどうかは人が確かめる。
-/

namespace Houan

/-- 日付は YYYYMMDD の自然数。大小がそのまま前後になる。 -/
abbrev Date := Nat

def year (d : Date) : Nat := d / 10000
def month (d : Date) : Nat := d / 100 % 100

/-- 年度は 4 月始まりで、初日の属する西暦年で表す（令和9年度 = 2027）。 -/
def fiscalYear (d : Date) : Nat := if month d ≥ 4 then year d else year d - 1

/-- 政令・内閣府令に任された値。法律は大小関係も含めて何も決めていない。 -/
structure Params where
  /-- 所得下限額（第9条1項1号） -/
  incomeFloor : Nat
  /-- 所得上限額。扶養児童の数ごとに定める（第9条1項2号） -/
  incomeCap : Nat → Nat
  /-- 純負担基準額（第9条1項3号） -/
  netBurdenFloor : Int
  /-- 配偶者の前年の合計所得金額の上限（第9条1項4号） -/
  spouseCap : Nat

structure Child where
  /-- 前年12月31日の現況の年齢 -/
  age : Nat
  /-- 所得税法上の居住者か -/
  resident : Bool
  /-- 地方税法上の扶養親族か -/
  dependent : Bool
  deriving Repr

structure Person where
  /-- 勤労所得の金額（第9条1項1号。給与収入からの計算方法は政令） -/
  earned : Nat
  /-- 前年の合計所得金額（第9条1項2号） -/
  totalIncome : Nat
  /-- 第9条1項3号の左辺（住民税所得割×倍数＋社会保険料控除−公的年金等収入）。
  社会保険料控除からは、内閣府令で定める社会保険料の分を除いた額。負になりうる -/
  netBurden : Int
  /-- 第9条1項3号で除かれる「内閣府令で定める」社会保険料の控除額。第9条2項の期間は除かずに含める -/
  excludedInsurance : Nat := 0
  children : List Child
  /-- 基準日に国内に住所があるか（第9条4項） -/
  livesInJapan : Bool
  /-- 基準日に法律上の配偶者がいれば、その前年の合計所得金額 -/
  spouse : Option Nat
  /-- 基準日に事実上の婚姻関係の相手がいれば、その前年の合計所得金額 -/
  deFactoPartner : Option Nat := none
  deriving Repr

/--
扶養児童に数えるか。`window` は第9条2項の期間内の読み替えを当てるかどうか。
期間外: 扶養親族のうち 19 歳未満の居住者。期間内:「年齢十六歳未満の者」に読み替え。
-/
def countsAsChild (window : Bool) (c : Child) : Bool :=
  if window then c.dependent && decide (c.age < 16)
  else c.dependent && decide (c.age < 19) && c.resident

def childCount (window : Bool) (p : Person) : Nat :=
  (p.children.filter (countsAsChild window)).length

def spouseOk (P : Params) (spouse : Option Nat) : Bool :=
  match spouse with
  | none => true
  | some s => decide (s ≤ P.spouseCap)

/-- 第9条1項3号の純負担。第9条2項の期間は「内閣府令で定めるものに係るものを除く」が「いう」に読み替わる。 -/
def netBurdenOf (window : Bool) (p : Person) : Int :=
  if window then p.netBurden + p.excludedInsurance else p.netBurden

/--
第9条1項・2項・4項の支給要件。`window` が真なら第9条2項の読み替えで 4 号を外し、
扶養児童の定義と 3 号の社会保険料の範囲を差し替える。配偶者は法律上の配偶者だけを見る（読みの一つ。`Findings` の F8 参照）。
-/
def eligible (P : Params) (window : Bool) (p : Person) : Bool :=
  decide (p.earned > P.incomeFloor) &&
  decide (p.totalIncome ≤ P.incomeCap (childCount window p)) &&
  decide (netBurdenOf window p > P.netBurdenFloor) &&
  (window || spouseOk P p.spouse) &&
  p.livesInJapan

/-- 第9条2項の期間: 令和9年4月1日から令和11年3月31日まで。 -/
def windowStart : Date := 20270401
def windowEnd : Date := 20290331

/-- 読み A: 規定を当てはめる日で期間内かを決める（条文の字面）。 -/
def inWindowByDate (d : Date) : Bool := decide (windowStart ≤ d ∧ d ≤ windowEnd)

/-- 読み B: 支給の対象になる年度で決める（令和9年度・令和10年度分）。 -/
def inWindowByFiscalYear (fy : Nat) : Bool := fy == 2027 || fy == 2028

/-- 附則第1条4号: 第28条は令和11年1月1日から施行。 -/
def article28Start : Date := 20290101

/-- 第28条1項: 当該年度の初日の属する年の3月15日までに届け出る。 -/
def article28Deadline (fy : Nat) : Date := fy * 10000 + 315

/-- 第28条1項の「特定有配偶者」: 配偶者がいて、本人の前年の合計所得金額が 4 号の額を超える者。 -/
def mustFile28 (P : Params) (p : Person) : Bool :=
  p.spouse.isSome && decide (p.totalIncome > P.spouseCap)

/-- 第10条: 年度ごとにどの項で額を決めるか。3〜5 項は「第一項の規定にかかわらず」。 -/
inductive AmountRule where
  | art10_1 | art10_3 | art10_4 | art10_5
  deriving DecidableEq, Repr

def amountRule (fy : Nat) : AmountRule :=
  if fy = 2027 then .art10_3
  else if fy = 2028 then .art10_4
  else if fy = 2029 then .art10_5
  else .art10_1

/-- 第10条3〜5項がそれぞれ当てはまる年度（項ごとに独立に書いたもの）。 -/
def art10_3Applies (fy : Nat) : Bool := fy == 2027
def art10_4Applies (fy : Nat) : Bool := fy == 2028
def art10_5Applies (fy : Nat) : Bool := fy == 2029

/-- 第11条1項ただし書・5項・6項と第13条1項にかかわる、ある年度の初めの状態。 -/
structure CertStatus where
  /-- 前年度までに認定を受けたことがある -/
  certifiedBefore : Bool
  /-- その認定が第11条6項で取り消されている -/
  revoked : Bool
  /-- 基準日の住所が前年1月1日と同じ市町村 -/
  sameMunicipality : Bool
  /-- 当該年度に支給要件に当てはまる（受給資格者） -/
  eligibleNow : Bool

/-- 第13条1項: 受給者は「認定を受けている者」。取り消された認定は含まない。 -/
def holdsCertification (s : CertStatus) : Bool := s.certifiedBefore && !s.revoked

/-- ただし書の読み A:「前年度までに認定を受けた者」を字面どおり読み、取り消された人も含める。 -/
def exemptLiteral (s : CertStatus) : Bool := s.eligibleNow && s.certifiedBefore && s.sameMunicipality

/-- ただし書の読み B:「引き続き…支給を受けようとする」を、認定が続いている人に限ると読む。 -/
def exemptContinuing (s : CertStatus) : Bool := s.eligibleNow && holdsCertification s && s.sameMunicipality

/-- 第11条5項: 認定が続いていて、引き続き要件に当てはまる人は、市町村長が額を決める（請求は要らない）。 -/
def decidedByArt11_5 (s : CertStatus) : Bool := s.eligibleNow && holdsCertification s

end Houan
