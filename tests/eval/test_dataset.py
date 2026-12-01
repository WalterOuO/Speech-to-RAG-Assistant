from eval.acqpod.dataset import EPISODES, load_questions


def test_episodes_are_the_27_qa_episodes_sorted():
    assert len(EPISODES) == 27 and list(EPISODES) == sorted(EPISODES)
    assert {"qualcomm", "visa", "nvidia_part_i_the_gpu_company_19932006"} <= set(EPISODES)


def test_load_questions_numbers_rows_and_maps_gpt4_columns(tmp_path):
    p = tmp_path / "acquired-qa-evaluation.csv"
    header = ("question,human_answer,ai_answer_without_the_transcript,ai_answer_without_transcript_correctness,"
              "ai_answer_with_the_transcript,ai_answer_with_the_transcript_correctness,"
              "quality_rating_for_answer_with_transcript,post_url,file_name\n")
    p.write_bytes((header + "Q1,Fr\x8fres,w1,INCORRECT,t1,CORRECT,5,u,qualcomm\n"
                   "Q2,A2,w2,PARTIAL,t2,INCORRECT,3,u,visa\n").encode("latin-1"))
    qs = load_questions(tmp_path)
    assert [q.qid for q in qs] == ["q01", "q02"]
    assert qs[0].human_answer == "Frères" and qs[0].file_name == "qualcomm"
    assert (qs[0].gpt4_with, qs[0].gpt4_with_label) == ("t1", "CORRECT")
    assert (qs[0].gpt4_without, qs[0].gpt4_without_label) == ("w1", "INCORRECT")
    assert (qs[1].gpt4_without, qs[1].gpt4_without_label) == ("w2", "PARTIAL")
