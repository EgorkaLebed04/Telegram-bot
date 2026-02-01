from sqlalchemy import Integer, Column, String, BigInteger, ForeignKey, UniqueConstraint
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class Word(Base):
    __tablename__ = 'words'
    id = Column(Integer, primary_key=True, autoincrement=True)
    russian_word = Column(String(255), nullable=False)
    english_word = Column(String(255), nullable=False)
    __table_args__ = (UniqueConstraint('russian_word', 'english_word', name='uq_words'),)



class User(Base):
    __tablename__ = 'users'
    id = Column(BigInteger, primary_key=True)
    user_name = Column(String(255))
    first_name = Column(String(255))


class User_Words(Base):
    __tablename__ = 'user_words'
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey('users.id', ondelete='CASCADE'))
    word_id = Column(Integer, ForeignKey('words.id', ondelete='CASCADE'))
    __table_args__ = (UniqueConstraint('user_id', 'word_id', name='uq_user_word'),)


def create_tables(engine):
    Base.metadata.create_all(engine)

def drop_tables(engine):
    Base.metadata.drop_all(engine)