class SlotTaken(Exception):
    pass


class PatientNotFound(Exception):
    def __init__(self, patient_id: int):
        super().__init__(f"patient {patient_id} not found")
        self.patient_id = patient_id
