import Houan.Basic

/-!
# 見つかったこと

定理の名前は `site/houan.html` の各項目と `houan/findings.json` の `theorem` に対応する。
-/

namespace Houan

/-! ## 例に使う人と政令の値（値そのものに意味はない） -/

def sampleWorker : Person :=
  { earned := 3000000, totalIncome := 2000000, netBurden := 500000,
    children := [], livesInJapan := true, spouse := none }

def paramsLoose : Params :=
  { incomeFloor := 1000000, incomeCap := fun n => 3000000 + 1000000 * n,
    netBurdenFloor := 0, spouseCap := 1000000 }

def paramsTight : Params := { paramsLoose with incomeFloor := 5000000 }

/-! ## F1 委任: 誰がもらえるかは法律では決まらない（第9条1項） -/

/-- 同じ人でも、政令の値しだいで受給できたりできなかったりする。 -/
theorem f1_same_person_depends_on_order :
    eligible paramsLoose false sampleWorker = true ∧
    eligible paramsTight false sampleWorker = false := by decide

/-- どんな人でも、政令の値の選び方しだいで要件から外れる。 -/
theorem f1_anyone_can_be_excluded (p : Person) : ∃ P : Params, eligible P false p = false :=
  ⟨{ incomeFloor := p.earned, incomeCap := fun _ => 0, netBurdenFloor := 0, spouseCap := 0 },
   by simp [eligible]⟩

/-! ## F2 整合: 第28条の届出は第9条1項4号の確認と表裏になっている -/

/--
夫婦 a・b で、a が第28条の届出をしなければならないのは、
b が 4 号（配偶者の所得）で要件から外れるときとちょうど同じ。
第28条の「前年の合計所得金額」は届け出る本人の所得と読む。
-/
theorem f2_article28_matches_item4 (P : Params) (a b : Person)
    (ha : a.spouse = some b.totalIncome) (hb : b.spouse = some a.totalIncome) :
    mustFile28 P a = !spouseOk P b.spouse := by
  simp only [mustFile28, spouseOk, ha, hb, Option.isSome_some, Bool.true_and]
  by_cases h : a.totalIncome ≤ P.spouseCap
  · simp [h, Nat.not_lt.mpr h]
  · simp [h, Nat.lt_of_not_le h]

/-! ## F3 整合: 第28条の施行日と第9条2項の期間がかみ合っている -/

/-- 配偶者の要件が戻る年度（令和11年度以降）は、届出の期限がすべて第28条の施行日より後。 -/
theorem f3_filing_deadline_after_start (fy : Nat) (h0 : fy ≥ 2027)
    (h : inWindowByFiscalYear fy = false) :
    article28Start ≤ article28Deadline fy := by
  simp [inWindowByFiscalYear] at h
  show 20290101 ≤ fy * 10000 + 315
  omega

/-- 届出の期限が施行日より前に来る年度は、配偶者の要件が外れている令和9・10年度だけ。 -/
theorem f3_early_deadlines_only_in_window (fy : Nat) (h0 : fy ≥ 2027)
    (h : article28Deadline fy < article28Start) :
    inWindowByFiscalYear fy = true := by
  have h' : fy * 10000 + 315 < 20290101 := h
  simp only [inWindowByFiscalYear, Bool.or_eq_true, beq_iff_eq]
  omega

/-! ## F4 あいまい: 第9条2項の期間は「当てはめる日」か「どの年度の分か」か -/

/-- 令和10年度分の認定の請求が、第11条3項（災害などで遅れた請求）により令和11年4月10日になった日。 -/
def lateDate : Date := 20290410

/-- 年度で読めば期間内、日付で読めば期間外になる。 -/
theorem f4_readings_disagree :
    inWindowByFiscalYear 2028 = true ∧ inWindowByDate lateDate = false := by decide

def marriedWorker : Person := { sampleWorker with spouse := some 5000000 }

/-- 配偶者の所得が多い人は、読み方しだいで令和10年度分をもらえるかどうかが変わる。 -/
theorem f4_outcome_differs :
    eligible paramsLoose (inWindowByFiscalYear 2028) marriedWorker = true ∧
    eligible paramsLoose (inWindowByDate lateDate) marriedWorker = false := by decide

/-! ## F5 読み替えによる差: 扶養児童の定義が期間の内と外で変わる（第9条1項2号・2項） -/

def childAbroad : Child := { age := 10, resident := false, dependent := true }
def teenAtHome : Child := { age := 17, resident := true, dependent := true }

/-- 国外に住む 10 歳の子は期間内だけ、国内の 17 歳の子は期間外だけ数える。 -/
theorem f5_child_definition_shifts :
    countsAsChild true childAbroad = true ∧ countsAsChild false childAbroad = false ∧
    countsAsChild true teenAtHome = false ∧ countsAsChild false teenAtHome = true := by decide

def parentAbroadChild : Person :=
  { sampleWorker with totalIncome := 3500000, children := [childAbroad] }

/-- 子の数え方が変わると、同じ所得でも所得上限を超えるかどうかが変わる。 -/
theorem f5_outcome_differs :
    eligible paramsLoose true parentAbroadChild = true ∧
    eligible paramsLoose false parentAbroadChild = false := by decide

/-- 3 号で除かれる社会保険料だけで純負担基準額を超える人は、期間内だけ要件に当てはまる。 -/
def insuredWorker : Person := { sampleWorker with netBurden := 0, excludedInsurance := 300000 }

theorem f5_net_burden_shifts :
    eligible paramsLoose true insuredWorker = true ∧
    eligible paramsLoose false insuredWorker = false := by decide

/-! ## F6 整合: 第21条1項の費用の分け方は合計がちょうど全額になる -/

/--
国の割合を g/d（2/3 以上）とし、残りを都道府県と市町村が半分ずつ持つ。
1/(2d) を単位に数えると 国 2g・都道府県 d−g・市町村 d−g で、合計は 2d（全額）。
国の割合が 1 を超えないことは条文に書いていないので仮定に置いた。
-/
theorem f6_cost_shares_add_up (g d : Nat) (_hmin : 3 * g ≥ 2 * d) (hmax : g ≤ d) :
    2 * g + (d - g) + (d - g) = 2 * d := by omega

/-! ## F7 衝突（解消済み）: 第10条の額の決め方は年度ごとに一つに決まる -/

/-- 3〜5 項が同じ年度に重なることはない。 -/
theorem f7_overrides_do_not_overlap (fy : Nat) :
    (art10_3Applies fy && art10_4Applies fy) = false ∧
    (art10_3Applies fy && art10_5Applies fy) = false ∧
    (art10_4Applies fy && art10_5Applies fy) = false := by
  simp [art10_3Applies, art10_4Applies, art10_5Applies]
  omega

/-- 「第一項の規定にかかわらず」で 3〜5 項が 1 項に優先すると読めば、どの年度も決め方が一つだけになる。 -/
theorem f7_rule_is_unique (fy : Nat) :
    (amountRule fy = .art10_3 ↔ art10_3Applies fy = true) ∧
    (amountRule fy = .art10_4 ↔ art10_4Applies fy = true) ∧
    (amountRule fy = .art10_5 ↔ art10_5Applies fy = true) := by
  unfold amountRule art10_3Applies art10_4Applies art10_5Applies
  by_cases h7 : fy = 2027 <;> by_cases h8 : fy = 2028 <;> by_cases h9 : fy = 2029 <;> simp_all

/-! ## F8 あいまい: 「配偶者」に事実婚を含むか（第9条1項4号と第16条1項） -/

/-- 第16条1項のように、事実上の婚姻関係の相手も配偶者に数える読み。 -/
def eligibleWithDeFacto (P : Params) (window : Bool) (p : Person) : Bool :=
  eligible P window p && (window || spouseOk P p.deFactoPartner)

def cohabitingWorker : Person := { sampleWorker with deFactoPartner := some 5000000 }

/-- 第16条は事実婚を含むと書き、第9条は書いていない。読み方で結果が変わる。 -/
theorem f8_spouse_scope_changes_outcome :
    eligible paramsLoose false cohabitingWorker = true ∧
    eligibleWithDeFacto paramsLoose false cohabitingWorker = false := by decide

/-! ## F9 あいまい: 認定を取り消された人は、認定を受け直すのか（第11条1項ただし書・5項・6項、第13条1項） -/

/-- 二つの読みで、認定を受け直さなければならないかが分かれる人がいる（取り消された後に再び要件に当てはまった人）。 -/
theorem f9_readings_disagree :
    ∃ s : CertStatus, exemptLiteral s ≠ exemptContinuing s :=
  ⟨{ certifiedBefore := true, revoked := true, sameMunicipality := true, eligibleNow := true }, by decide⟩

/--
ただし書を字面どおり読むと、取り消された後に再び要件に当てはまった人は、認定の義務を免れるのに
認定を受けている者（受給者）でも、第11条5項で額を決めてもらえる人でもない。
-/
theorem f9_literal_reading_leaves_gap :
    ∃ s : CertStatus, exemptLiteral s = true ∧ holdsCertification s = false ∧ decidedByArt11_5 s = false :=
  ⟨{ certifiedBefore := true, revoked := true, sameMunicipality := true, eligibleNow := true }, rfl, rfl, rfl⟩

/-- 「引き続き」を認定が続いている人に限ると読めば、認定の義務を免れる人は必ず第11条5項で額が決まる。 -/
theorem f9_continuing_reading_closes_gap (s : CertStatus) :
    exemptContinuing s = true → decidedByArt11_5 s = true := by
  cases s with
  | mk c r m e => cases c <;> cases r <;> cases m <;> cases e <;> decide

end Houan
