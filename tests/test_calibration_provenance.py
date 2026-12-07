"""A matching-backend continuation must retain actual input feature bytes."""
from pathlib import Path
import sqlite3,tempfile,unittest
from graftgs.calibration_gpu import feature_signature


class FeatureIdentity(unittest.TestCase):
    def test_signature_tracks_input_not_matches(self):
        base=Path(__file__).resolve().parents[1]/'.test_tmp';base.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=base) as d:
            p=Path(d)/'features.db';c=sqlite3.connect(p)
            c.executescript('''CREATE TABLE cameras(camera_id,model,width,height,params);
              CREATE TABLE images(image_id,name,camera_id);
              CREATE TABLE keypoints(image_id,rows,cols,data);
              CREATE TABLE descriptors(image_id,rows,cols,data);
              CREATE TABLE matches(pair_id,rows,data);''')
            c.execute('INSERT INTO cameras VALUES(1,1,100,80,?)',(b'camera',))
            c.execute("INSERT INTO images VALUES(1,'train.jpg',1)")
            c.execute('INSERT INTO keypoints VALUES(1,1,2,?)',(b'xy',))
            c.execute('INSERT INTO descriptors VALUES(1,1,128,?)',(b'descriptor',));c.commit()
            original=feature_signature(p)
            c.execute('INSERT INTO matches VALUES(12,1,?)',(b'match',));c.commit()
            self.assertEqual(original,feature_signature(p))
            c.execute('UPDATE descriptors SET data=?',(b'changed',));c.commit()
            self.assertNotEqual(original,feature_signature(p));c.close()

    def test_identity_includes_camera_name_and_calibration(self):
        base=Path(__file__).resolve().parents[1]/'.test_tmp';base.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=base) as d:
            p=Path(d)/'features.db';c=sqlite3.connect(p)
            c.executescript('''CREATE TABLE cameras(camera_id,model,width,height,params);
              CREATE TABLE images(image_id,name,camera_id);CREATE TABLE keypoints(image_id,rows,cols,data);
              CREATE TABLE descriptors(image_id,rows,cols,data);
              INSERT INTO cameras VALUES(1,1,100,80,X'01');INSERT INTO images VALUES(1,'a.jpg',1);''');c.commit()
            before=feature_signature(p)
            c.execute("UPDATE images SET name='b.jpg'");c.commit()
            self.assertNotEqual(before,feature_signature(p))
            before=feature_signature(p);c.execute('UPDATE cameras SET width=101');c.commit()
            self.assertNotEqual(before,feature_signature(p));c.close()

if __name__=='__main__':unittest.main()
