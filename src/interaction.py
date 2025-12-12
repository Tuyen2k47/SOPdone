# src/interaction.py
class InteractionEngine:
    def __init__(self):
        pass 

    def process(self, objects, hands):
        current_interactions = []
        if not hands or not objects:
            return current_interactions

        for hand in hands:
            index_tip = hand['index_tip']
            thumb_tip = hand['thumb_tip']
            px = int((index_tip[0] + thumb_tip[0]) / 2)
            py = int((index_tip[1] + thumb_tip[1]) / 2)

            for obj in objects:
                x1, y1, x2, y2 = obj['bbox']
                padding = 20
                is_inside_x = (x1 - padding) < px < (x2 + padding)
                is_inside_y = (y1 - padding) < py < (y2 + padding)
                
                if is_inside_x and is_inside_y:
                    current_interactions.append({
                        "hand_id": hand['id'],
                        "item_label": obj['label'],
                        "status": "HOLDING"
                    })
                    
        return current_interactions