# HW6 - Toy File System
Tahmudun Nabi

## Implementation

The file system uses a bytearray as a disk rather than creating separate files on the computer. I used 256 blocks of 256 bytes each and reserved the first 19 blocks for metadata. The rest of the disk is available for directories, file contents and indirect pointer blocks. The bitmaps keep track of which inodes and blocks are in use.

For smaller files, the inode holds the block numbers directly. If a file needs more than ten blocks, the remaining block numbers go into an indirect block. The maximum file size is 18,944 bytes because an inode can reach 74 data blocks. When reading a file, the program only returns the number of bytes recorded in its inode so the extra space in the last block is not included.

I used first-fit to find free blocks and inodes. Before writing anything, the program checks that the path is valid and that there is enough room. This is especially important when replacing a file because a failed write should not erase the old contents. Removing a file clears its inode and frees all of its data blocks, including the indirect block if it has one.

## Test results

The worked example starts with one inode and one data block in use for the root directory. After creating /docs, writing a five-byte file in it and writing a 600-byte file in the root, the file system reports four inodes and six data blocks in use. The 600-byte file uses blocks 22, 23 and 24. Removing the five-byte file frees inode 2 and block 21, which can then be reused by a new file.

The boundary tests produced these results. The total includes the indirect pointer block when one is needed.

| File size in bytes | Total blocks |
| --- | ---: |
| 256 | 1 |
| 257 | 2 |
| 2560 | 10 |
| 2561 | 12 |
| 18944 | 75 |
| 18945 | File too large |

The automated tests also check that the ninth file in a directory causes it to grow to two blocks. They check what happens when the disk or inode table fills up, and compare the disk before and after failed commands. The save and load test checks that the file contents and file system counts stay the same after reopening the image. All of these checks passed in the test environment.

## Conclusion

The main part of this assignment was keeping the bitmaps, inodes and directory entries consistent with each other. A file might appear to be deleted even if one of its blocks was never freed, so checking the bitmap after operations helps catch that kind of mistake. Keeping the file system separate from the command loop also makes it possible to use the same class for storing history, logs and aliases in PyShell.
