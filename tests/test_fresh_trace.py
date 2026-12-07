import unittest
from graftgs.fresh_audit import opened_model_reads

class TestTrace(unittest.TestCase):
    def test_native_resolved_symlink_read(self):
        line='123 openat(AT_FDCWD, "cache/pretrain.pth", O_RDONLY) = 5</weights/pretrain.pth>'
        self.assertEqual(opened_model_reads([line]),(['/weights/pretrain.pth'],[]))
    def test_writes_and_failed_probes_are_not_reads(self):
        lines=['123 openat(AT_FDCWD, "new.ply", O_WRONLY|O_CREAT, 0666) = 4</run/new.ply>',
               '123 openat(AT_FDCWD, "absent.ply", O_RDONLY) = -1 ENOENT (No such file)']
        self.assertEqual(opened_model_reads(lines),([],[]))
    def test_truncated_proof_is_rejected(self):
        line='123 openat(AT_FDCWD, "old.ply", O_RDONLY) = 4'
        self.assertEqual(opened_model_reads([line]),([],[line]))
    def test_read_write_model_is_checked(self):
        line='123 openat(AT_FDCWD, "points.npy", O_RDWR) = 4</old/points.npy>'
        self.assertEqual(opened_model_reads([line])[0],['/old/points.npy'])
    def test_interleaved_resumed_open(self):
        lines=['123 openat(AT_FDCWD, "old.ply", O_RDONLY <unfinished ...>',
               '124 openat(AT_FDCWD, "code.py", O_RDONLY) = 4</source/code.py>',
               '123 <... openat resumed>) = 5</old/model.ply>']
        self.assertEqual(opened_model_reads(lines),(['/old/model.ply'],[]))

if __name__=='__main__':unittest.main()
