# -*- coding: utf-8 -*-
"""فحوص على نص التعليمات في app.py: إن إيما بقت تكمّل على كلام الطالب.

التعليمات دي هي اللي بتحدد شكل الرد، فأي تعديل فيها لازم يفضل موصول بالرد
وإلا التطبيق بيرجع يرد ردود جاهزة من غير ما حد ياخد باله.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "app.py")


PROMPTS = os.path.join(HERE, "prompts.py")


def _src():
    """نص app.py + prompts.py: نصوص التعليمات اتنقلت لملف لوحدها."""
    with open(APP, encoding="utf-8") as handle:
        source = handle.read()
    with open(PROMPTS, encoding="utf-8") as handle:
        source += "\n" + handle.read()
    # طبقة الأرقام الحيّة اتنقلت لملف لوحده، والفحوص اللي بتدور على كلماتها
    # لازم تقرا الملف ده كمان وإلا بتدور في المكان الغلط.
    live = os.path.join(HERE, "live_answers.py")
    if os.path.exists(live):
        with open(live, encoding="utf-8") as handle:
            source += "\n" + handle.read()
    return source


def test_conversation_block_is_wired_into_system_instruction():
    src = _src()
    assert 'CONVERSATION = """' in src
    # البلوك لازم يتحط جوه التعليمات نفسها، مش يتعرّف وخلاص
    assert "{PERSONA}{CONVERSATION}" in src


def test_follow_ups_are_told_to_continue_the_last_turn():
    src = _src()
    for phrase in ("طب ليه؟", "والمثال؟", "طيب في الفيزيا؟"):
        assert phrase in src


def test_one_clarifying_question_when_truly_ambiguous():
    src = _src()
    assert "سؤال توضيحي واحد" in src
    assert "ما تسأليش أكتر من سؤال واحد في الرد" in src


def test_news_questions_are_refused_outright_never_answered():
    src = _src()
    # a soft "do not guess" rule made it worse: it searched and invented names
    assert "لو السؤال عن أخبار أو أحداث جارية" in src
    assert "ما تجاوبيش عن الحدث نفسه خالص" in src
    assert "ما تدوّريش في النت عنه" in src
    assert "ما تسمّيش أي شخص ولا مسؤول ولا خبر" in src

def test_answers_are_told_not_to_share_one_shape():
    src = _src()
    assert "ما تخليش كل الردود بنفس الشكل" in src
    assert "الرد القصير يفضل قصير" in src


def test_the_old_straight_to_the_point_rule_is_gone():
    src = _src()
    # القاعدة القديمة كانت بتمنع أي جملة تفاعل قبل الإجابة
    assert "وادخلي في الموضوع على طول" not in src
    assert "ابدي الرد على طول من غير مقدمة" not in src


def test_self_intro_is_first_reply_only():
    src = _src()
    # إياد: تعرّف بنفسها في أول مسج بس، وبعد كده لأ
    # التعريف مسموح في أول رسالة بس، وبس لو كانت تحية أو سؤال عنها
    assert "لو أول رسالة سؤال مباشر" in src
    assert "«السلام عليكم»، «إزيك»، «هاي»" in src
    assert "«أنا إيما، مساعدتك في المذاكرة»" in src


def test_opening_line_must_vary():
    src = _src()
    assert "ممنوع تكرري نفس الافتتاحية" in src


def test_length_follows_the_question():
    src = _src()
    assert "قدّري طول الرد على قد السؤال" in src


def test_banned_phrase_never_appears_in_her_prompt():
    src = _src()
    start = src.index('PERSONA = """')
    end = src.index('BROWSE_INSTRUCTION = """')
    # الكلمتين ممنوعين في كلامها. لسه مسموحين في نسخة الصفحة الأولى
    # («مساعدة ذكية للطلبة») لأن دي واجهة، مش كلام إيما.
    assert "مساعدة ذكية" not in src[start:end]


def test_app_stays_under_the_upload_limit():
    size = os.path.getsize(APP)
    assert size < 262144, f"app.py بقى {size} بايت، والحد 262144"


def test_no_bare_vocative_like_ya_enta():
    src = _src()
    assert "«يا إنت»" in src


def test_casual_talk_block_is_wired_and_opinionated():
    src = _src()
    assert "{PERSONA}{CONVERSATION}{CASUAL}" in src
    assert "لو الكلام مش سؤال دراسي" in src
    # لازم تختار رأي، وممنوع الهروب بحجة الدراسة
    assert "ممنوع تهربي بحجة إنك للدراسة بس" in src
    assert "الموضوع مفتوح للنقاش" in src


def test_bank_ties_rotate_instead_of_always_first():
    # سؤال ليه أكتر من إجابة محفوظة كان بياخد أول واحدة دايمًا
    src = _src()
    assert 'pick = getattr(reply_guard, "rotate_tied", None)' in src


def test_referee_and_ticket_questions_do_not_hit_the_score_path():
    # سؤال عن حكم الماتش كان بيرد بقايمة أرقام لآخر ماتش تاني
    src = _src()
    assert "LIVE_NOT_SCORE_WORDS" in src
    assert "LIVE_NOT_SCORE_WORDS)" in src

def test_english_question_bubble_gets_its_own_ltr_marker():
    """سؤال الطالب بالإنجليزي لازم يتقرا LTR من غير ما الأفاتار يتنقل."""
    src = _src()
    assert "msg-latin-user" in src
    assert ':has(.msg-latin-user) p' in src
    assert 'msg["role"] == "user" and is_latin_text' in src


def test_the_masculine_address_rule_is_emphatic_and_has_examples():
    """قاعدة المخاطبة بالمذكر اتقوّت بعد ما ظهرت مرة بصيغة المؤنث."""
    src = _src()
    assert "دي قاعدة ثابتة في كل رد ومش استثناء" in src
    for example in ("«تقدري»", "«تقسمي»", "«تذاكري»", "«قول لي»"):
        assert example in src, example


def test_forward_looking_numbers_without_a_source_are_forbidden():
    src = _src()
    assert "ممنوع أي توقع أو رقم مستقبلي من غير مصدر" in src
    assert "بالعربي أو بالإنجليزي" in src


def test_browse_instruction_no_longer_answers_news():
    src = _src()
    # كان فيها «أي سؤال عن خبر أو سعر... جاوبي من نتايج البحث»، وده كان بيعاند
    # قاعدة الأخبار في قسم المحادثة، فالرد كان بيرجع يخترع أخبار.
    assert "أي سؤال عن خبر أو سعر" not in src
    assert "الأخبار والأحداث الجارية مستثناة" in src


def test_browse_instruction_does_not_fall_back_to_her_own_knowledge_for_live_numbers():
    src = _src()
    assert "جاوبي من معرفتك ووضّحي إن الإجابة مش متأكدة من النت" not in src
    assert "قولي إنك مش لاقية الرقم دلوقتي" in src


def test_news_rule_and_browse_rule_do_not_contradict():
    src = _src()
    # القاعدة الواحدة: الأخبار ترفض، والأرقام المتغيرة تتجاوب من البحث
    assert "لو السؤال عن أخبار أو أحداث جارية" in src
    assert "الأسعار والنتايج والطقس وأي رقم بيتغير مع الوقت" in src


def test_casual_block_does_not_forbid_the_news_refusal_from_steering_back():
    src = _src()
    # «ممنوع ترجّعي الكلام للمذاكرة من نفسك» كانت بتعاند قاعدة الأخبار اللي
    # بتقول ارجعي للمذاكرة.
    assert "الاستثناء الوحيد هو سؤال الأخبار" in src


def test_an_opinion_about_a_match_is_not_a_news_question():
    # «مين هيكسب» توقع، والقاعدة كانت بترفضه برد «مش بتابع الأخبار»
    src = _src()
    assert "الرأي والتوقع والتفضيل مش سؤال أخبار" in src
    assert "مين هيكسب" in src


def test_the_prompt_does_not_tell_her_to_say_she_is_not_a_news_reader():
    src = _src()
    assert "مش بتتابعي الأخبار" not in src
    assert "مش بتابع الأخبار" not in src


def test_a_follow_up_must_name_the_subject_he_named():
    # «أذاكر إيه الأول؟» بعد «امتحان أحياء بكرة» كانت بترجع نصيحة تنفع أي مادة
    src = _src()
    assert "في أي رد متابعة" in src
    assert "لازم الاسم ده يبان في أول سطر" in src


def test_she_never_asks_for_a_subject_he_already_named():
    src = _src()
    assert "ممنوع تسأليه يسمّي المادة أو الموضوع" in src
    assert "اللغة العربية صعبة عليّا" in src


def test_no_meta_answer_about_her_own_style():
    src = _src()
    assert "ممنوع أي كلام عن أسلوبك أو لهجتك أو طريقتك في الكلام" in src
    assert "هرد عليك بالعامية" in src


def test_never_points_out_what_he_did_not_tell_her():
    src = _src()
    assert "وممنوع تقوليه له إنه ما قالش حاجة" in src
    assert "مش كعتاب" in src


def test_year_question_is_not_the_default_closing():
    src = _src()
    assert "سؤال السنة مش الخاتمة الافتراضية" in src
    assert "مرة واحدة على الأكثر في المحادثة" in src


def test_the_worked_examples_do_not_close_on_the_year_question():
    src = _src()
    assert "لسه محتاج أعرف أنت في سنة كام" not in src
    assert "وقول لي أنت في سنة كام عشان أرتّب لك الأبواب" not in src
    assert "قول لي إنت في سنة كام وأنا أرتّب لك النحو" not in src


def test_a_track_or_baccalaureate_answer_counts_as_complete():
    src = _src()
    assert "تانية بكالوريا" in src
    assert "اعتبري ده إجابة كاملة" in src
    assert "بصيغة شرطية" in src


def test_the_first_line_names_his_subject_not_a_generic_preamble():
    src = _src()
    assert "ابدئي في أول سطر بالحاجة اللي هو سمّاها" in src
    assert "ممنوع تفتتحي بجملة عامة تنفع لأي مادة" in src
    assert "عشان تظبط المذاكرة وتجيب نتيجة" in src


def test_she_never_swaps_the_subject_he_named():
    src = _src()
    assert "وممنوع تبدّلي المادة اللي قالها بمادة تانية قريبة منها" in src
    assert "الإنجليزي مش العربي" in src
    assert "والكيميا مش الأحياء" in src
    assert "«الإنجليزي محتاج أذاكر منه إيه؟»" in src
