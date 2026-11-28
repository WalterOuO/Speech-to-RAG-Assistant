from eval.acqpod.dataset import EPISODES


def test_episodes_are_the_27_qa_episodes_sorted():
    assert len(EPISODES) == 27 and list(EPISODES) == sorted(EPISODES)
    assert {"qualcomm", "visa", "nvidia_part_i_the_gpu_company_19932006"} <= set(EPISODES)
