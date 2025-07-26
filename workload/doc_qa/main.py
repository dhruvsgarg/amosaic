from workflows.configs import WORKFLOWS
from engine import QAWorkflow

if __name__ == "__main__":
    components = WORKFLOWS["X7"]
    workflow = QAWorkflow(**components)
    result = workflow.run("""Give a response in less than 150 words, keep it crisp. 
                          The questions are: What were the main challenges to tackle in the Sprint case study? How did Adobe help?
                          Among the different solution approaches described, reason about which one gave maximum returns with respect to benefits?""")