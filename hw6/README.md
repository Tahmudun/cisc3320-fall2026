# HW6 - Toy File System

This is a small file system that runs on a simulated 64 KB disk. It uses Python 3 and does not need any additional packages.

## Running the program

From the hw6 folder:

```bash
python3 toyfs.py
```

The program uses `disk.img` by default. If the image does not exist, it starts with a blank file system. It saves the image when you exit. You can also use a different image by running `python3 toyfs.py demo.img`.

## Commands

```text
fsstat
mkdir /docs
write /docs/a.txt hello
ls /docs
cat /docs/a.txt
stat /docs/a.txt
save
exit
```

Start the program again with the same image and run `cat /docs/a.txt` to check that the file is still there. Other commands are `rm /path`, `load`, `save filename.img`, `load filename.img`, and `check`. Use absolute paths. Repeated slashes and trailing slashes are ignored. Relative paths and the . and .. entries are not supported. The name limit is 28 bytes. The write command replaces the previous contents of a file.

If an image has the wrong size or superblock, the program reports an error instead of overwriting it. Use a new image filename to start over.

## Design

I used one bytearray of 65,536 bytes for the disk. Each block is 256 bytes. Block 0 is the superblock, blocks 1 and 2 hold the inode and data bitmaps, blocks 3 through 18 hold the inode table, and blocks 19 through 255 hold data. The root directory starts at inode 0 and uses block 19.

The inode records are 64 bytes each. A file can use ten direct pointers and one indirect pointer block. Each directory entry takes 32 bytes, so eight entries fit in one block. When a directory runs out of entry slots, it gets another block. I do not shrink directory blocks when entries are removed, but deleting the directory releases all its blocks.

I search the bitmaps from the beginning to find free inodes and blocks. Before changing the disk, I check the path and how much space the operation needs, including an extra directory block if needed. When replacing a file, its old blocks count toward the available space. This lets the allocator reuse them without losing the old file if the new one does not fit.

The ToyFS class returns results and raises FSError for file system errors. The command loop handles the printing. Each public operation uses the same lock so that the class can be reused in PyShell. The temporary lists and dictionaries returned by methods are not the stored file system; the actual data and metadata are all in the disk bytearray.

## Testing

```bash
python3 test_toyfs.py
```

The tests cover the worked example, file size boundaries, directory growth, running out of space and inodes, repeated reuse, and saving and loading the disk. Failed operations are checked against a copy of the disk from before the operation. The consistency checker compares the blocks marked in the bitmap with the blocks used by the inodes.
