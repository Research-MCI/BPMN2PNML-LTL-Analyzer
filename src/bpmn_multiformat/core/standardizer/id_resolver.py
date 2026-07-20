from collections import defaultdict

def resolve_conflicts(parsed_data: dict) -> dict:
    """
    Menyelesaikan konflik ID dengan menambahkan suffix numerik jika ada tabrakan.
    """
    used_ids = set()
    id_map = defaultdict(int)

    def fix_id(entity):
        original_id = entity.get("id")
        new_id = original_id

        while new_id in used_ids:
            id_map[original_id] += 1
            new_id = f"{original_id}_{id_map[original_id]}"

        if new_id != original_id:
            entity["id"] = new_id

        used_ids.add(new_id)
        return entity

    for process in parsed_data.get("processes", []):
        process = fix_id(process)

        for element in process.get("flowElements", []):
            element = fix_id(element)

        for data in process.get("dataObjects", []):
            data = fix_id(data)

        for assoc in process.get("associations", []):
            assoc = fix_id(assoc)

        for msg in process.get("messageFlows", []):
            msg = fix_id(msg)

    for shape in parsed_data.get("diagrams", []):
        shape = fix_id(shape)

    return parsed_data
