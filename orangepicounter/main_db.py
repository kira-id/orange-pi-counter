from orangepicounter.database.firestore_sync import FirestoreSync


if __name__ == "__main__":
    sync = FirestoreSync()
    sync.sync_all()
