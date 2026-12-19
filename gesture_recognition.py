import math
import config

class GestureRecognizer:
    def __init__(self):
        self.tip_ids = [4, 8, 12, 16, 20] 
    
    def detect_gesture(self, lm_list):
        """
        Analyzes the landmark list to determine the current gesture.
        Returns:
            gesture_name (str): "MOVE", "CLICK", "PAUSE", "NEUTRAL"
            info (dict): Additional info like distance or finger status
        """
        if len(lm_list) == 0:
            return "NEUTRAL", {}

      
        fingers = []
        
      
        if lm_list[self.tip_ids[0]][1] > lm_list[self.tip_ids[0] - 1][1]: 
                                                                           
                                                                           
                                                                           
            
            pass 

        #
        for id in range(1, 5):
            if lm_list[self.tip_ids[id]][2] < lm_list[self.tip_ids[id] - 2][2]: 
                fingers.append(1)
            else:
                fingers.append(0)
        
        
        
       
        
        
        
        
        ind_x, ind_y = lm_list[8][1], lm_list[8][2]
        thumb_x, thumb_y = lm_list[4][1], lm_list[4][2]
        dist_idx = math.hypot(ind_x - thumb_x, ind_y - thumb_y)
        
        
        mid_x, mid_y = lm_list[12][1], lm_list[12][2]
        dist_mid = math.hypot(mid_x - thumb_x, mid_y - thumb_y)

       

       
        if dist_idx < config.CLICK_DISTANCE_THRESHOLD:
             return "CLICK", {"distance": dist_idx}

       
        if dist_mid < config.CLICK_DISTANCE_THRESHOLD:
             return "RIGHT_CLICK", {"distance": dist_mid}

        

       
       
        if fingers == [0, 0, 0, 0]:
             return "PAUSE", {}

       

        
        if fingers == [1, 1, 0, 0]:
           
            return "SCROLL", {}

       
        if fingers == [1, 0, 0, 0]:
            return "MOVE", {}
        
       
        return "NEUTRAL", {"distance_idx": dist_idx, "distance_mid": dist_mid}
